package vn.timmolietsi.app.presentation.post

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.presentation.app.LocalAppConfig
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.Picker
import vn.timmolietsi.app.presentation.common.SectionTitle
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

private data class Spec(val f: FormField, val label: String, val number: Boolean = false, val multi: Boolean = false,
                        val only: PostKind? = null)

private val MARTYR = listOf(
    Spec(FormField.MARTYR_NAME, "Họ tên liệt sĩ"),
    Spec(FormField.ALIASES, "Tên gọi khác (cách nhau bằng dấu phẩy)"),
    Spec(FormField.BIRTH_YEAR, "Năm sinh", number = true),
    Spec(FormField.COMMUNE, "Quê quán – xã/phường"),
    Spec(FormField.DISTRICT, "Quê quán – huyện/quận"),
    Spec(FormField.PROVINCE, "Quê quán – tỉnh (ghi tên cũ cũng được, VD Hà Nam Ninh)"),
    Spec(FormField.FATHER, "Tên cha", only = PostKind.SEEKING),
    Spec(FormField.MOTHER, "Tên mẹ", only = PostKind.SEEKING),
    Spec(FormField.UNIT, "Đơn vị (VD: Trung đoàn 24, E24, F304)"),
    Spec(FormField.RANK, "Cấp bậc"),
    Spec(FormField.POSITION, "Chức vụ"),
    Spec(FormField.ENLIST_DATE, "Ngày/năm nhập ngũ"),
    Spec(FormField.DEATH_YEAR, "Năm hy sinh", number = true),
    Spec(FormField.DEATH_DATE, "Ngày hy sinh (nếu biết)"),
    Spec(FormField.DEATH_PLACE, "Nơi hy sinh"),
    Spec(FormField.DEATH_REASON, "Lý do hy sinh"),
    Spec(FormField.KNOWN_BURIAL, "Nơi an táng đã biết (nếu có)", only = PostKind.SEEKING),
)
private val GRAVE = listOf(
    Spec(FormField.CEMETERY, "Tên nghĩa trang / nơi an táng"),
    Spec(FormField.GRAVE_LOCATION, "Vị trí mộ (khu / hàng / số mộ)"),
    Spec(FormField.INSCRIPTION, "Thông tin ghi trên bia", multi = true),
)

@Composable
fun EditPostScreen(editId: Long?, back: () -> Unit, openQuick: () -> Unit = {}, onSaved: (Long) -> Unit) {
    val vm = appViewModel(key = "edit-${editId ?: "new"}") { EditPostViewModel(it.postRepository, it.savePost, it.currentUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    LaunchedEffect(editId) { vm.onAction(EditPostAction.Init(editId)) }
    CollectEffects(vm.effects) {
        if (it is EditPostEffect.Saved) {
            toast(if (it.uploadErrors.isNotEmpty()) "Đã lưu bài, nhưng chưa tải được: ${it.uploadErrors.joinToString("; ")}. " +
                "Thêm lại ở màn hình chi tiết bài."
            else if (it.pendingReview) "Đã gửi. Bài sẽ hiển thị công khai sau khi người kiểm duyệt duyệt." else "Đã lưu.")
            onSaved(it.id)
        }
    }

    Scaffold(topBar = { TopBar(if (editId == null) "Đăng bài mới" else "Sửa bài", back) }) { inner ->
        if (!s.loaded) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        Column(
            Modifier.fillMaxSize().padding(inner).imePadding().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (editId == null) {
                androidx.compose.material3.OutlinedButton(onClick = openQuick, modifier = Modifier.fillMaxWidth()) {
                    Text("Không muốn điền nhiều ô? Viết một đoạn, máy đọc giúp")
                }
                Text("Mục đích đăng bài:", style = MaterialTheme.typography.titleSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(s.kind == PostKind.SEEKING, { vm.onAction(EditPostAction.Kind(PostKind.SEEKING)) }, label = { Text("Tìm mộ") })
                    FilterChip(s.kind == PostKind.PROVIDING, { vm.onAction(EditPostAction.Kind(PostKind.PROVIDING)) },
                        label = { Text("Cung cấp thông tin") })
                }
            }
            Picker("Vai trò của bạn", ProviderRole.entries, s.posterRole, { it.label }) { r -> r?.let { vm.onAction(EditPostAction.Role(it)) } }
            Text(
                if (s.kind == PostKind.SEEKING) "Chỉ cần điền những gì bạn biết. Càng nhiều thông tin, càng dễ tìm ra kết quả khớp."
                else "Ghi chính xác thông tin trên bia mộ, hoặc kể lại vị trí chôn cất. Không đăng số điện thoại công khai.",
                style = MaterialTheme.typography.bodySmall,
            )
            TipsCard(LocalAppConfig.current.postTips)
            OutlinedTextField(s.title, { vm.onAction(EditPostAction.Title(it)) }, Modifier.fillMaxWidth(),
                label = { Text("Tiêu đề *") }, singleLine = true)
            SectionTitle("Thông tin liệt sĩ")
            MARTYR.filter { it.only == null || it.only == s.kind }.forEach { Input(it, s[it.f]) { v -> vm.onAction(EditPostAction.Set(it.f, v)) } }
            if (s.kind == PostKind.PROVIDING) {
                SectionTitle("Thông tin phần mộ")
                GRAVE.forEach { Input(it, s[it.f]) { v -> vm.onAction(EditPostAction.Set(it.f, v)) } }
            }
            SectionTitle("Di vật & lời kể")
            Input(Spec(FormField.RELICS, "Di vật (chôn cùng hoặc còn giữ: tăng, bi đông, bút, thư…)", multi = true), s[FormField.RELICS]) {
                vm.onAction(EditPostAction.Set(FormField.RELICS, it))
            }
            Input(Spec(FormField.BURIAL_STORY, "Lời kể về vị trí chôn cất: địa hình, mốc, cách chôn, ai kể…", multi = true),
                s[FormField.BURIAL_STORY]) { vm.onAction(EditPostAction.Set(FormField.BURIAL_STORY, it)) }
            SectionTitle("Mô tả thêm")
            Text(
                if (s.completeness.sufficient) "Các ô chính đã đủ: phần này chỉ cần kể thêm điều chưa có ô để ghi."
                else "Thông tin nào có ô riêng ở trên thì nên điền vào ô đó; phần mô tả dùng cho điều chưa có ô để ghi.",
                style = MaterialTheme.typography.bodySmall,
            )
            OutlinedTextField(s.body, { vm.onAction(EditPostAction.Body(it)) }, Modifier.fillMaxWidth(), minLines = 4,
                label = { Text("Thư từ, giấy báo tử (chép lại chữ), lời kể của đồng đội…") })
            Input(Spec(FormField.CONTACT, "Liên hệ để kết nối (SĐT/Zalo) – không công khai; chỉ gửi người muốn liên hệ khi bạn bấm Đồng ý"), s[FormField.CONTACT]) {
                vm.onAction(EditPostAction.Set(FormField.CONTACT, it))
            }
            AttachmentsSection(s.attachments, onAdd = { vm.onAction(EditPostAction.AddAttachments(it)) },
                onRemove = { vm.onAction(EditPostAction.RemoveAttachment(it)) }, onTooLarge = toast)
            Text("Bài được người kiểm duyệt xem trước khi hiển thị công khai.", style = MaterialTheme.typography.bodySmall)
            CompletenessBar(s.completeness)
            ErrorText(s.error)
            Button(enabled = !s.saving && s.title.isNotBlank(), modifier = Modifier.fillMaxWidth(),
                onClick = { vm.onAction(EditPostAction.Save) }) {
                Text(when {
                    s.saving && s.attachments.isNotEmpty() -> "Đang gửi bài và tải ${s.attachments.size} ảnh/file…"
                    editId == null -> "Gửi bài"
                    else -> "Lưu và gửi duyệt lại"
                })
            }
        }
    }
}

@Composable
private fun Input(spec: Spec, value: String, onChange: (String) -> Unit) {
    OutlinedTextField(
        value, { onChange(if (spec.number) it.filter(Char::isDigit).take(4) else it) }, Modifier.fillMaxWidth(),
        label = { Text(spec.label) }, singleLine = !spec.multi, minLines = if (spec.multi) 3 else 1,
        keyboardOptions = if (spec.number) KeyboardOptions(keyboardType = KeyboardType.Number) else KeyboardOptions.Default,
    )
}

/** Lời khuyên đăng bài (lấy từ máy chủ, đổi được mà không cần cập nhật app). */
@Composable
private fun TipsCard(tips: List<String>) {
    var open by androidx.compose.runtime.saveable.rememberSaveable { androidx.compose.runtime.mutableStateOf(true) }
    androidx.compose.material3.Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(verticalAlignment = androidx.compose.ui.Alignment.CenterVertically) {
                Text("💡 Ghi thế nào để tìm nhanh, chính xác", style = MaterialTheme.typography.titleSmall,
                    modifier = Modifier.weight(1f))
                androidx.compose.material3.TextButton(onClick = { open = !open }) { Text(if (open) "Thu gọn" else "Xem") }
            }
            if (open) tips.forEach { Text("• $it", style = MaterialTheme.typography.bodySmall) }
        }
    }
}

/** Thanh độ đầy đủ: cho người đăng biết bài đã đủ để hệ thống tự so khớp chưa. */
@Composable
private fun CompletenessBar(c: Completeness) {
    val color = if (c.sufficient) androidx.compose.ui.graphics.Color(0xFF1A7F37) else androidx.compose.ui.graphics.Color(0xFF9A6700)
    Column(verticalArrangement = Arrangement.spacedBy(4.dp)) {
        Text("Đã điền ${c.filled}/${c.total} thông tin chính", style = MaterialTheme.typography.labelLarge, color = color)
        androidx.compose.material3.LinearProgressIndicator(
            progress = { c.filled.toFloat() / c.total }, modifier = Modifier.fillMaxWidth(), color = color,
        )
        Text(
            if (c.sufficient) "Đủ để hệ thống tự so khớp ngay từ các ô đã điền."
            else "Nên điền thêm: ${c.missing.joinToString(", ")}. Thiếu các ô này, hệ thống phải tự đọc phần mô tả "
                + "nên kết quả kém chính xác và chậm hơn.",
            style = MaterialTheme.typography.bodySmall,
        )
    }
}
