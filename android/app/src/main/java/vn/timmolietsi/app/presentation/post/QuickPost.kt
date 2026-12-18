package vn.timmolietsi.app.presentation.post

import androidx.compose.foundation.BorderStroke
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedCard
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.contentDescription
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.PendingAttachment
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.QuickPostPreview
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.usecase.QuickPostUseCase
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

data class QuickPostState(
    val text: String = "",
    val kind: PostKind? = null,          // null = để máy đoán
    val contact: String = "",
    val preview: QuickPostPreview? = null,
    val busy: Boolean = false,
    val error: String? = null,
    val attachments: List<PendingAttachment> = emptyList(),
)

sealed interface QuickPostAction {
    data class Text(val v: String) : QuickPostAction
    data class Kind(val v: PostKind) : QuickPostAction
    data class Contact(val v: String) : QuickPostAction
    data object Preview : QuickPostAction
    data object Submit : QuickPostAction
    data class AddAttachments(val items: List<PendingAttachment>) : QuickPostAction
    data class RemoveAttachment(val index: Int) : QuickPostAction
}

sealed interface QuickPostEffect {
    data class Saved(val id: Long, val pending: Boolean, val uploadErrors: List<String> = emptyList()) : QuickPostEffect
}

class QuickPostViewModel(private val useCase: QuickPostUseCase, private val posts: PostRepository? = null) :
    MviViewModel<QuickPostState, QuickPostAction, QuickPostEffect>(QuickPostState()) {
    override fun onAction(action: QuickPostAction) {
        when (action) {
            // Sửa văn bản thì kết quả đọc cũ không còn đúng
            is QuickPostAction.Text -> setState { copy(text = action.v, preview = null) }
            is QuickPostAction.Kind -> setState { copy(kind = action.v) }
            is QuickPostAction.Contact -> setState { copy(contact = action.v) }
            QuickPostAction.Preview -> run(true)
            QuickPostAction.Submit -> run(false)
            is QuickPostAction.AddAttachments -> setState { copy(attachments = (attachments + action.items).distinct()) }
            is QuickPostAction.RemoveAttachment -> setState {
                copy(attachments = attachments.filterIndexed { i, _ -> i != action.index })
            }
        }
    }

    private fun run(previewOnly: Boolean) {
        val s = currentState
        setState { copy(busy = true, error = null) }
        launch(onError = { e -> setState { copy(busy = false, error = e.message) } }) {
            if (previewOnly) {
                val p = useCase.preview(s.text, s.kind)
                setState { copy(busy = false, preview = p, kind = kind ?: p.kind) }
            } else {
                val kind = s.kind ?: s.preview?.kind ?: PostKind.SEEKING
                val post = useCase.submit(s.text, kind, s.contact, s.preview?.fields.orEmpty())
                val errors = posts?.let { uploadAttachments(it, post.id, s.attachments) }.orEmpty()
                setState { copy(busy = false, attachments = emptyList()) }
                emit(QuickPostEffect.Saved(post.id, post.reviewStatus != ReviewStatus.APPROVED, errors))
            }
        }
    }
}

private val LABELS = linkedMapOf(
    "martyr_name" to "Họ tên", "birth_year" to "Năm sinh", "death_year" to "Năm hy sinh",
    "hometown_commune" to "Xã", "hometown_district" to "Huyện", "hometown_province" to "Tỉnh",
    "unit" to "Đơn vị", "father_name" to "Tên cha", "mother_name" to "Tên mẹ",
    "cemetery" to "Nghĩa trang", "grave_location" to "Vị trí mộ", "death_place" to "Nơi hy sinh",
)

/** Đăng bài bằng một ô: kể bằng lời hoặc chép lại giấy báo tử, máy đọc giúp, người đăng xem lại rồi gửi. */
@Composable
fun QuickPostScreen(back: () -> Unit, openFullForm: () -> Unit, onSaved: (Long) -> Unit) {
    val vm = appViewModel(key = "quick-post") { QuickPostViewModel(it.quickPost, it.postRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    CollectEffects(vm.effects) {
        if (it is QuickPostEffect.Saved) {
            toast(if (it.uploadErrors.isNotEmpty()) "Đã gửi bài, nhưng chưa tải được: ${it.uploadErrors.joinToString("; ")}."
            else if (it.pending) "Đã gửi. Bài sẽ hiển thị sau khi người kiểm duyệt duyệt." else "Đã đăng.")
            onSaved(it.id)
        }
    }
    Scaffold(topBar = { TopBar("Đăng nhanh", back) }) { inner ->
        Column(
            Modifier.fillMaxSize().padding(inner).imePadding().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text("Kể bằng lời những gì bạn biết, hoặc chép lại giấy báo tử. Máy sẽ đọc ra họ tên, năm, quê, đơn vị… "
                + "để bạn xem lại trước khi gửi.", style = MaterialTheme.typography.bodySmall)
            OutlinedTextField(s.text, { vm.onAction(QuickPostAction.Text(it)) }, Modifier.fillMaxWidth(), minLines = 8,
                label = { Text("VD: Gia đình tôi tìm mộ liệt sĩ Nguyễn Văn An, sinh 1950, quê Hải Hậu, Nam Định, hy sinh 1972…") })
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                FilterChip(s.kind == PostKind.SEEKING, { vm.onAction(QuickPostAction.Kind(PostKind.SEEKING)) }, label = { Text("Tìm mộ") })
                FilterChip(s.kind == PostKind.PROVIDING, { vm.onAction(QuickPostAction.Kind(PostKind.PROVIDING)) },
                    label = { Text("Cung cấp thông tin") })
            }
            OutlinedTextField(s.contact, { vm.onAction(QuickPostAction.Contact(it)) }, Modifier.fillMaxWidth(), singleLine = true,
                label = { Text("Liên hệ để kết nối (SĐT/Zalo) – không công khai; chỉ gửi người muốn liên hệ khi bạn bấm Đồng ý") })
            // Nút to, chữ lớn: người dùng nhiều người cao tuổi (vùng bấm >= 56dp)
            OutlinedButton(enabled = !s.busy, onClick = { vm.onAction(QuickPostAction.Preview) },
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                Text("🔍  Xem máy đọc được gì", style = MaterialTheme.typography.titleMedium)
            }
            AttachmentsSection(s.attachments, onAdd = { vm.onAction(QuickPostAction.AddAttachments(it)) },
                onRemove = { vm.onAction(QuickPostAction.RemoveAttachment(it)) }, onTooLarge = toast)
            s.preview?.let { PreviewCard(it) }
            ErrorText(s.error)
            Button(enabled = !s.busy && s.text.isNotBlank(), onClick = { vm.onAction(QuickPostAction.Submit) },
                modifier = Modifier.fillMaxWidth().heightIn(min = 56.dp)) {
                Text("Gửi bài", style = MaterialTheme.typography.titleMedium)
            }
            OrDivider()
            FullFormCard(openFullForm)
        }
    }
}

/** Đường kẻ có chữ "hoặc" ở giữa: tách rõ hai cách đăng bài. */
@Composable
private fun OrDivider() {
    Row(Modifier.fillMaxWidth().padding(vertical = 8.dp), verticalAlignment = Alignment.CenterVertically) {
        HorizontalDivider(Modifier.weight(1f))
        Text("  hoặc  ", style = MaterialTheme.typography.titleSmall, color = MaterialTheme.colorScheme.onSurfaceVariant)
        HorizontalDivider(Modifier.weight(1f))
    }
}

/**
 * Lối sang form đầy đủ: thẻ lớn, viền đậm, chữ to, có lời giải thích và mũi tên,
 * để người lớn tuổi nhận ra đây là một lựa chọn bấm được (không phải dòng chữ nhỏ dễ bỏ qua).
 */
@Composable
private fun FullFormCard(onClick: () -> Unit) {
    OutlinedCard(
        onClick = onClick,
        modifier = Modifier.fillMaxWidth().heightIn(min = 72.dp)
            .semantics { contentDescription = "Điền theo mẫu từng ô. Mở form đăng bài đầy đủ" },
        border = BorderStroke(2.dp, MaterialTheme.colorScheme.primary),
    ) {
        Row(Modifier.padding(16.dp), verticalAlignment = Alignment.CenterVertically) {
            Text("📝", style = MaterialTheme.typography.headlineSmall)
            Column(Modifier.weight(1f).padding(horizontal = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text("Điền theo mẫu từng ô", style = MaterialTheme.typography.titleMedium,
                    fontWeight = FontWeight.Bold, color = MaterialTheme.colorScheme.primary)
                Text("Phù hợp khi bạn có giấy báo tử, Bằng Tổ quốc ghi công… và muốn ghi chính xác từng thông tin.",
                    style = MaterialTheme.typography.bodyMedium)
            }
            Text("›", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
        }
    }
}

@Composable
private fun PreviewCard(p: QuickPostPreview) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text("Máy hiểu: ${p.kind.label}", style = MaterialTheme.typography.titleSmall)
            Field("Tiêu đề", p.title)
            LABELS.forEach { (k, label) -> Field(label, p.fields[k]) }
            if (p.missing.isNotEmpty()) Text("Chưa thấy: ${p.missing.joinToString(", ")}. Nếu biết, hãy viết thêm vào đoạn trên.",
                style = MaterialTheme.typography.bodySmall)
            p.warnings.forEach { Text("⚠ $it", color = Color(0xFF9A6700), style = MaterialTheme.typography.bodySmall) }
            Text("Nguyên văn đoạn bạn viết vẫn được giữ trong bài, người kiểm duyệt sẽ đọc lại.",
                style = MaterialTheme.typography.labelSmall)
        }
    }
}
