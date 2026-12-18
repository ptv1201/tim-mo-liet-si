package vn.timmolietsi.app.presentation.record

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.MartyrRecord
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.SearchRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.SectionTitle
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

data class RecordState(
    val record: MartyrRecord? = null,
    val canModerate: Boolean = false,
    val showOriginal: Boolean = false,
    val error: String? = null,
)

sealed interface RecordAction {
    data class Load(val id: Long) : RecordAction
    data object ToggleOriginal : RecordAction
    data class Verify(val status: String, val note: String) : RecordAction
}

sealed interface RecordEffect {
    data class Toast(val msg: String) : RecordEffect
}

class RecordViewModel(
    private val search: SearchRepository,
    private val moderation: ModerationRepository,
    private val currentUser: GetCurrentUserUseCase,
) : MviViewModel<RecordState, RecordAction, RecordEffect>(RecordState()) {
    override fun onAction(action: RecordAction) {
        when (action) {
            is RecordAction.Load -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                val role = runCatching { currentUser().systemRole }.getOrDefault(SystemRole.USER)
                val rec = search.record(action.id)
                setState { copy(record = rec, canModerate = role.canModerate) }
            }
            RecordAction.ToggleOriginal -> setState { copy(showOriginal = !showOriginal) }
            is RecordAction.Verify -> {
                val id = currentState.record?.id ?: return
                launch(onError = { e -> emit(RecordEffect.Toast(e.message ?: "")) }) {
                    val rec = moderation.verifyRecord(id, action.status, action.note)
                    setState { copy(record = rec) }
                    emit(RecordEffect.Toast("Đã cập nhật trạng thái xác minh."))
                }
            }
        }
    }
}

private val FIELD_LABELS = mapOf(
    "birth_year" to "Năm sinh", "death_year" to "Năm hy sinh", "hometown" to "Quê quán", "unit" to "Đơn vị",
    "rank" to "Cấp bậc", "position" to "Chức vụ", "enlist_date" to "Nhập ngũ", "death_date" to "Ngày hy sinh",
    "death_reason" to "Lý do hy sinh", "death_place" to "Nơi hy sinh", "cemetery" to "Nơi an táng",
    "grave_location" to "Vị trí mộ", "father_name" to "Tên cha", "mother_name" to "Tên mẹ",
    "relatives" to "Người thân", "relics" to "Di vật", "burial_story" to "Lời kể vị trí chôn cất",
)

@Composable
fun RecordDetailScreen(id: Long, back: () -> Unit) {
    val vm = appViewModel(key = "record-$id") { RecordViewModel(it.searchRepository, it.moderationRepository, it.currentUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    val uri = LocalUriHandler.current
    var verifyDialog by remember { mutableStateOf<String?>(null) }
    LaunchedEffect(id) { vm.onAction(RecordAction.Load(id)) }
    CollectEffects(vm.effects) { if (it is RecordEffect.Toast) toast(it.msg) }

    Scaffold(topBar = { TopBar("Bản ghi liệt sĩ", back) }) { inner ->
        val r = s.record
        if (r == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        Column(Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp)) {
            Text("${r.sourceKindLabel} · ${r.verificationLabel}", style = MaterialTheme.typography.labelMedium,
                color = MaterialTheme.colorScheme.primary)
            Text("Liệt sĩ ${r.fullName}", style = MaterialTheme.typography.headlineSmall)
            SectionTitle("Thông tin liệt sĩ")
            Field("Quê quán", r.hometown)
            Field("Cấp bậc", r.rank)
            Field("Chức vụ", r.position)
            Field("Nhập ngũ", r.enlistDate)
            Field("Hy sinh", r.deathDate)
            Field("Lý do hy sinh", r.deathReason)
            Field("Nơi hy sinh", r.deathPlace)
            Field("Tên cha", r.fatherName)
            Field("Tên mẹ", r.motherName)
            Field("Người thân", r.relatives)
            Field("Nơi an táng", r.cemetery)
            Field("Vị trí mộ", r.graveLocation)
            Field("Di vật", r.relics)
            Field("Lời kể vị trí chôn cất", r.burialStory)

            SectionTitle("Nguồn của dữ kiện")
            Field("Nguồn", r.source)
            Field("Lưu ý", r.verificationNote)
            Field("Người cung cấp", "${r.providerName} – ${r.providerRoleLabel}")
            Field("Cấp bậc/đơn vị người cung cấp", r.providerDetail)
            Field("Đơn vị tiếp nhận", r.reportingOrg)
            Field("Thời điểm thu thập", r.collectedAt)
            if (r.filledFrom.isNotEmpty()) {
                // Bản ghi tổng hợp (luật D15): trường bản ghi này để trống được lấy từ nguồn khác cùng hồ sơ
                Field("Bổ sung từ nguồn khác", r.filledFrom.entries.joinToString("\n") { (f, src) ->
                    "${FIELD_LABELS[f] ?: f}: $src"
                })
            }
            if (r.otherSources.isNotEmpty()) {
                // Luật D15: cùng một liệt sĩ được nhiều danh sách ghi nhận -> gộp thành một, liệt kê các nguồn
                SectionTitle("Nguồn khác cùng ghi nhận (${r.otherSources.size})")
                r.otherSources.forEach { o ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
                        Column(Modifier.padding(12.dp)) {
                            Text(o.source, style = MaterialTheme.typography.labelLarge)
                            Text(o.sourceKindLabel, style = MaterialTheme.typography.labelSmall,
                                color = MaterialTheme.colorScheme.primary)
                            val years = listOfNotNull(o.birthYear?.let { "sinh $it" }, o.deathYear?.let { "hy sinh $it" })
                            Field("Họ tên", o.fullName + if (years.isEmpty()) "" else " (${years.joinToString(", ")})")
                            Field("Quê quán", o.hometown)
                            Field("Nơi an táng", o.cemetery)
                            Field("Vị trí mộ", o.graveLocation)
                            if (o.sourceUrl.isNotBlank()) {
                                TextButton(onClick = { runCatching { uri.openUri(o.sourceUrl) } }) { Text("Mở bản gốc") }
                            }
                        }
                    }
                }
            }
            if (s.canModerate) {
                Card(Modifier.padding(vertical = 8.dp)) {
                    Column(Modifier.padding(12.dp)) {
                        Text("Liên hệ người cung cấp (chỉ kiểm duyệt viên thấy)", style = MaterialTheme.typography.labelLarge)
                        Field("Điện thoại", r.providerPhone.ifBlank { "không có" })
                        Field("Địa chỉ", r.providerAddress)
                    }
                }
            }
            // Dữ liệu sưu tầm: không có yêu cầu liên hệ (luật D11). Mở trang gốc để liên hệ trực tiếp ở đó.
            vn.timmolietsi.app.presentation.contact.OriginalLinkButton(r.sourceUrl, filled = true)
            if (!s.canModerate) vn.timmolietsi.app.presentation.contact.NextStepsCard(r.nextSteps)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = { vm.onAction(RecordAction.ToggleOriginal) }) {
                    Text(if (s.showOriginal) "Ẩn nội dung gốc" else "Xem nội dung gốc")
                }
            }
            if (s.showOriginal) {
                Card { Column(Modifier.padding(12.dp)) { r.original.forEach { (k, v) -> Field(k, v) } } }
            }
            if (s.canModerate) {
                SectionTitle("Xác minh")
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = { verifyDialog = "verified" }) { Text("Đã xác minh") }
                    OutlinedButton(onClick = { verifyDialog = "disputed" }) { Text("Có sai lệch") }
                }
            }
            ScamWarning("Thông tin chưa xác minh chỉ mang tính gợi ý. Hãy đối chiếu giấy tờ và liên hệ cơ quan chức năng.")
        }
    }
    verifyDialog?.let { st ->
        ReasonDialog(
            if (st == "verified") "Xác nhận đã xác minh" else "Đánh dấu có sai lệch",
            "Ghi chú: đã đối chiếu với nguồn nào, sai lệch ở đâu…", "Lưu", required = st == "disputed",
            onDismiss = { verifyDialog = null },
        ) { note -> verifyDialog = null; vm.onAction(RecordAction.Verify(st, note)) }
    }
}
