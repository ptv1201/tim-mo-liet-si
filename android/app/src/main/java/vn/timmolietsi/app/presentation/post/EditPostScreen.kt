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
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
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
fun EditPostScreen(editId: Long?, back: () -> Unit, onSaved: (Long) -> Unit) {
    val vm = appViewModel(key = "edit-${editId ?: "new"}") { EditPostViewModel(it.postRepository, it.savePost, it.currentUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    LaunchedEffect(editId) { vm.onAction(EditPostAction.Init(editId)) }
    CollectEffects(vm.effects) {
        if (it is EditPostEffect.Saved) {
            toast(if (it.pendingReview) "Đã gửi. Bài sẽ hiển thị công khai sau khi người kiểm duyệt duyệt." else "Đã lưu.")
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
            OutlinedTextField(s.body, { vm.onAction(EditPostAction.Body(it)) }, Modifier.fillMaxWidth(), minLines = 4,
                label = { Text("Thư từ, giấy báo tử, lời kể của đồng đội…") })
            Input(Spec(FormField.CONTACT, "Liên hệ của bạn (chỉ người kiểm duyệt thấy, tùy chọn)"), s[FormField.CONTACT]) {
                vm.onAction(EditPostAction.Set(FormField.CONTACT, it))
            }
            Text("Bài được người kiểm duyệt xem trước khi hiển thị công khai. Ảnh bia mộ/giấy tờ thêm ở màn hình chi tiết sau khi đăng.",
                style = MaterialTheme.typography.bodySmall)
            ErrorText(s.error)
            Button(enabled = !s.saving && s.title.isNotBlank(), modifier = Modifier.fillMaxWidth(),
                onClick = { vm.onAction(EditPostAction.Save) }) { Text(if (editId == null) "Gửi bài" else "Lưu và gửi duyệt lại") }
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
