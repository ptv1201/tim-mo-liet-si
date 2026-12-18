package vn.timmolietsi.app.presentation.profile

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.User
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ConfirmDialog
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.Picker
import vn.timmolietsi.app.presentation.common.SectionTitle
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster
import vn.timmolietsi.app.presentation.search.PostCard

data class ProfileState(
    val user: User? = null,
    val name: String = "",
    val phone: String = "",
    val role: ProviderRole = ProviderRole.RELATIVE,
    val posts: List<Post> = emptyList(),
    val error: String? = null,
)

sealed interface ProfileAction {
    data object Load : ProfileAction
    data class Name(val v: String) : ProfileAction
    data class Phone(val v: String) : ProfileAction
    data class Role(val v: ProviderRole) : ProfileAction
    data object Save : ProfileAction
    data object Logout : ProfileAction
    data object DeleteAccount : ProfileAction
}

sealed interface ProfileEffect {
    data class Toast(val msg: String) : ProfileEffect
    data object LoggedOut : ProfileEffect
}

class ProfileViewModel(private val auth: AuthRepository, private val posts: PostRepository) :
    MviViewModel<ProfileState, ProfileAction, ProfileEffect>(ProfileState()) {
    private val onErr: (vn.timmolietsi.app.domain.DomainException) -> Unit = { e -> setState { copy(error = e.message) } }

    override fun onAction(action: ProfileAction) {
        when (action) {
            ProfileAction.Load -> launch(onErr) {
                val u = auth.currentUser()
                val mine = posts.myPosts()
                setState { copy(user = u, name = u.displayName, phone = u.phone, role = u.role, posts = mine) }
            }
            is ProfileAction.Name -> setState { copy(name = action.v) }
            is ProfileAction.Phone -> setState { copy(phone = action.v) }
            is ProfileAction.Role -> setState { copy(role = action.v) }
            ProfileAction.Save -> launch(onErr) {
                val u = auth.updateProfile(currentState.name.trim(), currentState.phone.trim(), currentState.role)
                setState { copy(user = u, error = null) }
                emit(ProfileEffect.Toast("Đã lưu."))
            }
            ProfileAction.Logout -> launch(onErr) { auth.logout(); emit(ProfileEffect.LoggedOut) }
            ProfileAction.DeleteAccount -> launch(onErr) { auth.deleteAccount(); emit(ProfileEffect.LoggedOut) }
        }
    }
}

@Composable
fun ProfileScreen(back: () -> Unit, openPost: (Long) -> Unit, onLoggedOut: () -> Unit) {
    val vm = appViewModel { ProfileViewModel(it.authRepository, it.postRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    var confirmDelete by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { vm.onAction(ProfileAction.Load) }
    CollectEffects(vm.effects) {
        when (it) {
            is ProfileEffect.Toast -> toast(it.msg)
            ProfileEffect.LoggedOut -> onLoggedOut()
        }
    }
    Scaffold(topBar = { TopBar("Tài khoản", back) }) { inner ->
        val u = s.user
        if (u == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        Column(
            Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(u.email, style = MaterialTheme.typography.bodyMedium)
            Text("Quyền: ${u.systemRole.label}", style = MaterialTheme.typography.labelLarge, color = MaterialTheme.colorScheme.primary)
            OutlinedTextField(s.name, { vm.onAction(ProfileAction.Name(it)) }, Modifier.fillMaxWidth(), label = { Text("Tên hiển thị") }, singleLine = true)
            Picker("Vai trò", ProviderRole.entries, s.role, { it.label }) { r -> r?.let { vm.onAction(ProfileAction.Role(it)) } }
            OutlinedTextField(
                s.phone, { vm.onAction(ProfileAction.Phone(it)) }, Modifier.fillMaxWidth(), singleLine = true,
                label = { Text("Số điện thoại tài khoản (không công khai)") }, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
            )
            Text("Không hiện công khai. Chỉ dùng DỰ PHÒNG: khi kết nối liên hệ mà bạn không ghi liên hệ riêng (trong bài đăng " +
                "hoặc khi gửi yêu cầu), số này được chuyển cho bên kia, và chỉ sau khi hai bên đồng ý.",
                style = MaterialTheme.typography.bodySmall)
            ErrorText(s.error)
            Button(onClick = { vm.onAction(ProfileAction.Save) }) { Text("Lưu") }
            SectionTitle("Bài của tôi (${s.posts.size})")
            s.posts.forEach { p -> PostCard(p) { openPost(p.id) } }
            SectionTitle("Phiên đăng nhập")
            OutlinedButton(onClick = { vm.onAction(ProfileAction.Logout) }) { Text("Đăng xuất") }
            TextButton(onClick = { confirmDelete = true }) { Text("Xóa tài khoản và toàn bộ dữ liệu", color = MaterialTheme.colorScheme.error) }
        }
    }
    if (confirmDelete) ConfirmDialog(
        "Xóa tài khoản?", "Tài khoản, bài đăng, bình luận và thông báo của bạn sẽ bị xóa vĩnh viễn, không thể khôi phục.",
        "Xóa vĩnh viễn", { confirmDelete = false },
    ) { confirmDelete = false; vm.onAction(ProfileAction.DeleteAccount) }
}
