package vn.timmolietsi.app.presentation.admin

import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import vn.timmolietsi.app.domain.model.DataJob
import vn.timmolietsi.app.domain.model.DataSource
import vn.timmolietsi.app.domain.model.ExcelPreview
import vn.timmolietsi.app.domain.repository.DataRepository
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ConfirmDialog
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.SectionTitle
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

// ----------------------------- State / Action / ViewModel -----------------------------
data class PickedFile(val name: String, val bytes: ByteArray)

data class DataUpdateState(
    val job: DataJob? = null,
    val file: PickedFile? = null,
    val source: String = "",
    val preview: ExcelPreview? = null,
    val busy: Boolean = false,
    val error: String? = null,
)

sealed interface DataUpdateAction {
    data object Load : DataUpdateAction
    data class Crawl(val kind: String) : DataUpdateAction
    data object Cancel : DataUpdateAction
    data class Pick(val file: PickedFile) : DataUpdateAction
    data class Source(val v: String) : DataUpdateAction
    data object Preview : DataUpdateAction
    data object Import : DataUpdateAction
}

class DataUpdateViewModel(private val repo: DataRepository) :
    MviViewModel<DataUpdateState, DataUpdateAction, String>(DataUpdateState()) {
    private val onErr: (vn.timmolietsi.app.domain.DomainException) -> Unit = { e ->
        setState { copy(busy = false, error = e.message) }
    }
    private var polling: Job? = null

    override fun onAction(action: DataUpdateAction) {
        when (action) {
            DataUpdateAction.Load -> launch(onErr) { show(repo.status()) }
            is DataUpdateAction.Crawl -> run { repo.crawl(action.kind) }
            DataUpdateAction.Cancel -> launch(onErr) { show(repo.cancel()) }
            is DataUpdateAction.Pick -> setState {
                copy(file = action.file, preview = null, error = null,
                    source = source.ifBlank { action.file.name.substringBeforeLast('.') })
            }
            is DataUpdateAction.Source -> setState { copy(source = action.v) }
            DataUpdateAction.Preview -> {
                val s = currentState
                val f = s.file ?: return
                setState { copy(busy = true, error = null) }
                launch(onErr) {
                    val p = repo.previewExcel(f.bytes, f.name, s.source.trim())
                    setState { copy(busy = false, preview = p) }
                }
            }
            DataUpdateAction.Import -> {
                val s = currentState
                val f = s.file ?: return
                run {
                    val job = repo.importExcel(f.bytes, f.name, s.source.trim())
                    setState { copy(file = null, preview = null) }
                    job
                }
            }
        }
    }

    private fun run(block: suspend () -> DataJob) {
        setState { copy(busy = true, error = null) }
        launch(onErr) {
            val st = block()
            show(st)
            emit("Đã bắt đầu. Có thể rời màn hình này, tác vụ vẫn chạy trên máy chủ.")
        }
    }

    private fun show(st: DataJob) {
        setState { copy(job = st, busy = false) }
        if (st.isRunning) poll()
    }

    /** Hỏi tiến độ mỗi 3 giây cho tới khi xong. */
    private fun poll() {
        if (polling?.isActive == true) return
        polling = launch(onErr) {
            while (true) {
                delay(3_000)
                val st = repo.status()
                setState { copy(job = st) }
                if (!st.isRunning) {
                    emit(when (st.state) {
                        "done" -> "Cập nhật xong: thêm ${st.newRecords} bản ghi."
                        "cancelled" -> "Đã dừng."
                        else -> "Cập nhật lỗi: ${st.error}"
                    })
                    break
                }
            }
        }
    }
}

// ----------------------------- Màn hình -----------------------------
private val CRAWL_TITLES = mapOf(
    "nguoiduado" to "🔄  Cập nhật nguoiduado.vn",
    "chinhsachquandoi" to "🔄  Cập nhật chinhsachquandoi.gov.vn",
)

/**
 * Quản trị viên cập nhật dữ liệu nguồn bằng 3 nút: cào lại nguoiduado, cào lại chinhsachquandoi,
 * nhập file Excel/CSV đã sưu tầm. Mọi tác vụ chạy nền trên máy chủ và chỉ thêm/cập nhật dòng mới (nhập tăng dần).
 */
@Composable
fun DataUpdateScreen(back: () -> Unit) {
    val vm = appViewModel { DataUpdateViewModel(it.dataRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    val context = LocalContext.current
    var confirm by remember { mutableStateOf<DataSource?>(null) }
    LaunchedEffect(Unit) { vm.onAction(DataUpdateAction.Load) }
    CollectEffects(vm.effects) { toast(it) }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.OpenDocument()) { uri: Uri? ->
        if (uri != null) {
            val name = context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)
                ?.use { c -> if (c.moveToFirst()) c.getString(0) else null } ?: "du_lieu.xlsx"
            context.contentResolver.openInputStream(uri)?.use { it.readBytes() }?.let {
                vm.onAction(DataUpdateAction.Pick(PickedFile(name, it)))
            }
        }
    }
    val running = s.job?.isRunning == true

    Scaffold(topBar = { TopBar("Cập nhật dữ liệu nguồn", back) }) { inner ->
        Column(
            Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp),
        ) {
            Text("Lấy dữ liệu mới từ các nguồn. Chỉ bản ghi mới hoặc đã thay đổi được thêm; bản ghi giống hệt được bỏ qua. "
                + "Sau khi cập nhật, bấm \"Quét nhanh\" ở màn hình Kiểm duyệt để so khớp dữ liệu mới.",
                style = MaterialTheme.typography.bodyMedium)
            s.job?.let { JobCard(it, onCancel = { vm.onAction(DataUpdateAction.Cancel) }) }
            ErrorText(s.error)

            SectionTitle("Cào lại từ website")
            val sources = s.job?.sources.orEmpty()
            sources.forEach { src ->
                BigAction(
                    title = CRAWL_TITLES[src.kind] ?: src.label,
                    lines = listOf("${"%,d".format(src.records)} bản ghi trong hệ thống" +
                        (if (src.lastUpdate.isNotBlank()) " · cập nhật gần nhất ${src.lastUpdate}" else ""), src.note),
                    enabled = !running && !s.busy,
                ) { confirm = src }
            }

            SectionTitle("Nhập file Excel đã sưu tầm")
            BigAction(
                title = "📄  " + (s.file?.let { "Đã chọn: ${it.name}" } ?: "Chọn file Excel / CSV"),
                lines = listOf("File .xlsx hoặc .csv, cột bất kỳ (Họ tên, Năm sinh, Quê quán, Đơn vị…). "
                    + "Máy tự nhận dòng tiêu đề và tên cột; bạn được xem trước khi nhập."),
                enabled = !running && !s.busy,
            ) {
                picker.launch(arrayOf(
                    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "text/csv",
                    "text/comma-separated-values", "application/vnd.ms-excel", "application/octet-stream",
                ))
            }
            s.file?.let { f ->
                OutlinedTextField(s.source, { vm.onAction(DataUpdateAction.Source(it)) }, Modifier.fillMaxWidth(),
                    singleLine = true, label = { Text("Tên nguồn (VD: Danh sách liệt sĩ xã Hải Anh, 2026)") })
                OutlinedButton(enabled = !s.busy && s.source.isNotBlank(), onClick = { vm.onAction(DataUpdateAction.Preview) },
                    modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                    Text("🔍  Xem trước ${f.name}", style = MaterialTheme.typography.titleMedium)
                }
                s.preview?.let { p ->
                    PreviewCard(p)
                    Button(enabled = !s.busy && !running && p.rowsOk > 0, onClick = { vm.onAction(DataUpdateAction.Import) },
                        modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                        Text("Nhập ${p.rowsOk} dòng vào hệ thống", style = MaterialTheme.typography.titleMedium)
                    }
                }
            }
        }
    }
    confirm?.let { src ->
        ConfirmDialog(
            "Cập nhật ${src.label}?",
            "${src.note} Máy chủ sẽ mở trình duyệt để cào dữ liệu; bạn có thể rời màn hình này và bấm Dừng bất cứ lúc nào.",
            "Bắt đầu", { confirm = null },
        ) { confirm = null; vm.onAction(DataUpdateAction.Crawl(src.kind)) }
    }
}

/** Nút lớn cho thao tác chính: tiêu đề đậm, giải thích bên dưới, vùng bấm cao. */
@Composable
private fun BigAction(title: String, lines: List<String>, enabled: Boolean, onClick: () -> Unit) {
    OutlinedCard(
        onClick = onClick, enabled = enabled, modifier = Modifier.fillMaxWidth().heightIn(min = 72.dp),
        border = BorderStroke(2.dp, if (enabled) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.outlineVariant),
    ) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text(title, style = MaterialTheme.typography.titleMedium, fontWeight = FontWeight.Bold,
                color = if (enabled) MaterialTheme.colorScheme.primary else MaterialTheme.colorScheme.onSurfaceVariant)
            lines.filter { it.isNotBlank() }.forEach { Text(it, style = MaterialTheme.typography.bodySmall) }
        }
    }
}

@Composable
private fun JobCard(j: DataJob, onCancel: () -> Unit) {
    if (j.state == "idle") return
    val (label, color) = when (j.state) {
        "running" -> "Đang chạy" to MaterialTheme.colorScheme.primary
        "done" -> "Hoàn tất" to Color(0xFF1A7F37)
        "cancelled" -> "Đã dừng" to Color(0xFF9A6700)
        else -> "Lỗi" to MaterialTheme.colorScheme.error
    }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("$label · ${j.kindLabel}", style = MaterialTheme.typography.titleSmall, color = color)
            Text("Bắt đầu ${j.startedAt}" + (if (j.finishedAt.isNotBlank()) " · xong ${j.finishedAt}" else "") +
                (if (j.by.isNotBlank()) " · ${j.by}" else ""), style = MaterialTheme.typography.labelSmall)
            if (j.isRunning) {
                LinearProgressIndicator(Modifier.fillMaxWidth())
                Field("Tiến độ", j.progress.ifBlank { "đang khởi động…" })
            }
            if (j.state == "done") Field("Kết quả", "thêm ${j.newRecords} bản ghi mới\n${j.summary}")
            if (j.error.isNotBlank()) Text(j.error, color = color, style = MaterialTheme.typography.bodySmall)
            if (j.log.isNotEmpty() && (j.isRunning || j.state == "failed")) {
                Text(j.log.takeLast(6).joinToString("\n"), fontFamily = FontFamily.Monospace,
                    style = MaterialTheme.typography.labelSmall,
                    modifier = Modifier.fillMaxWidth().background(MaterialTheme.colorScheme.surfaceVariant, RoundedCornerShape(6.dp))
                        .padding(8.dp))
            }
            if (j.isRunning) {
                OutlinedButton(enabled = !j.cancelRequested, onClick = onCancel) {
                    Text(if (j.cancelRequested) "Đang dừng…" else "Dừng")
                }
            }
        }
    }
}

@Composable
private fun PreviewCard(p: ExcelPreview) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Máy đọc được: ${p.rowsOk}/${p.rowsTotal} dòng hợp lệ", style = MaterialTheme.typography.titleSmall)
            Field("Sheet", "${p.sheet} (tiêu đề ở dòng ${p.headerRow})")
            Field("Cột nhận ra", p.mapping.joinToString("; "))
            if (p.unmapped.isNotEmpty()) Field("Cột bỏ qua", p.unmapped.joinToString(", "))
            if (p.skipped.isNotEmpty()) Field("Dòng bỏ qua", p.skipped.joinToString("; "))
            if (p.nameless > 0) Field("Mộ chưa rõ tên", "${p.nameless} (vẫn nhập, không so khớp)")
            p.warnings.take(5).forEach { Text("⚠ $it", color = Color(0xFF9A6700), style = MaterialTheme.typography.bodySmall) }
            if (p.sampleRows.isNotEmpty()) {
                Text("Vài dòng đầu:", style = MaterialTheme.typography.labelLarge)
                p.sampleRows.take(5).forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
            }
        }
    }
}
