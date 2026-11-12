package vn.timmolietsi.app.presentation.admin

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.model.UserAction
import vn.timmolietsi.app.domain.repository.AdminRepository
import vn.timmolietsi.app.domain.usecase.ManageUserUseCase
import vn.timmolietsi.app.presentation.common.Badge
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

data class AdminUsersState(
    val query: String = "",
    val filter: String = "",
    val users: List<AdminUser> = emptyList(),
    val loading: Boolean = false,
    val error: String? = null,
)

sealed interface AdminUsersAction {
    data class Query(val v: String) : AdminUsersAction
    data class Filter(val v: String) : AdminUsersAction
    data object Search : AdminUsersAction
    data class Act(val userId: Long, val action: UserAction, val reason: String = "") : AdminUsersAction
}

sealed interface AdminUsersEffect {
    data class Toast(val msg: String) : AdminUsersEffect
}

class AdminUsersViewModel(private val repo: AdminRepository, private val manage: ManageUserUseCase) :
    MviViewModel<AdminUsersState, AdminUsersAction, AdminUsersEffect>(AdminUsersState()) {
    override fun onAction(action: AdminUsersAction) {
        when (action) {
            is AdminUsersAction.Query -> setState { copy(query = action.v) }
            is AdminUsersAction.Filter -> { setState { copy(filter = action.v) }; search() }
            AdminUsersAction.Search -> search()
            is AdminUsersAction.Act -> launch(onError = { e -> emit(AdminUsersEffect.Toast(e.message ?: "")) }) {
                val u = manage(action.userId, action.action, action.reason)
                setState { copy(users = users.map { if (it.id == u.id) u else it }) }
                emit(AdminUsersEffect.Toast("${action.action.label}: ${u.displayName}"))
            }
        }
    }

    private fun search() {
        setState { copy(loading = true, error = null) }
        launch(onError = { e -> setState { copy(loading = false, error = e.message) } }) {
            val list = repo.users(currentState.query, currentState.filter)
            setState { copy(users = list, loading = false) }
        }
    }
}

@Composable
fun AdminUsersScreen(back: () -> Unit) {
    val vm = appViewModel { AdminUsersViewModel(it.adminRepository, it.manageUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    var locking by remember { mutableStateOf<AdminUser?>(null) }
    LaunchedEffect(Unit) { vm.onAction(AdminUsersAction.Search) }
    CollectEffects(vm.effects) { if (it is AdminUsersEffect.Toast) toast(it.msg) }

    Scaffold(topBar = { TopBar("Quản trị người dùng", back) }) { inner ->
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Column(Modifier.padding(12.dp)) {
                    OutlinedTextField(
                        s.query, { vm.onAction(AdminUsersAction.Query(it)) }, Modifier.fillMaxWidth(), singleLine = true,
                        label = { Text("Tìm theo email hoặc tên") },
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { vm.onAction(AdminUsersAction.Search) }),
                    )
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        listOf("" to "Tất cả", "reported" to "Bị báo cáo", "moderators" to "Kiểm duyệt viên", "locked" to "Đã khóa")
                            .forEach { (code, label) -> FilterChip(s.filter == code, { vm.onAction(AdminUsersAction.Filter(code)) }, label = { Text(label) }) }
                    }
                    ErrorText(s.error)
                }
            }
            items(s.users, key = { it.id }) { u ->
                Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp)) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                            Text(u.displayName, style = MaterialTheme.typography.titleSmall)
                            if (u.systemRole != SystemRole.USER) Badge(u.systemRole.label, Color(0xFF0969DA))
                            if (!u.isActive) Badge("Đã khóa", Color(0xFFCF222E))
                        }
                        Text("${u.email} · ${u.role?.label ?: ""}", style = MaterialTheme.typography.bodySmall)
                        Text("${u.postCount} bài · ${u.reportCount} lần bị báo cáo", style = MaterialTheme.typography.labelSmall)
                        Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            if (u.systemRole == SystemRole.USER) {
                                OutlinedButton(onClick = { vm.onAction(AdminUsersAction.Act(u.id, UserAction.MAKE_MODERATOR)) }) { Text("Cấp quyền kiểm duyệt") }
                            } else if (u.systemRole == SystemRole.MODERATOR) {
                                OutlinedButton(onClick = { vm.onAction(AdminUsersAction.Act(u.id, UserAction.REMOVE_MODERATOR)) }) { Text("Thu quyền kiểm duyệt") }
                            }
                            if (u.isActive) TextButton(onClick = { locking = u }) { Text("Khóa", color = MaterialTheme.colorScheme.error) }
                            else TextButton(onClick = { vm.onAction(AdminUsersAction.Act(u.id, UserAction.UNLOCK)) }) { Text("Mở khóa") }
                        }
                    }
                }
            }
        }
    }
    locking?.let { u ->
        ReasonDialog("Khóa ${u.displayName}?", "Lý do: đăng thông tin sai, spam, lừa đảo… Người này bị đăng xuất ngay.", "Khóa",
            onDismiss = { locking = null }) { reason -> locking = null; vm.onAction(AdminUsersAction.Act(u.id, UserAction.LOCK, reason)) }
    }
}
