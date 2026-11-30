package vn.timmolietsi.app.presentation.notifications

import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.AppNotification
import vn.timmolietsi.app.domain.model.MyMatch
import vn.timmolietsi.app.domain.repository.NotificationRepository
import vn.timmolietsi.app.presentation.common.ConfirmDialog
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel

// ----------------------------- Thông báo -----------------------------
data class NotificationsState(val items: List<AppNotification>? = null, val error: String? = null)

sealed interface NotificationsAction {
    data object Load : NotificationsAction
    data object ReadAll : NotificationsAction
    data class Open(val n: AppNotification) : NotificationsAction
    data class Delete(val id: Long) : NotificationsAction
    /** Xóa mọi thông báo đã đọc */
    data object ClearRead : NotificationsAction
}

sealed interface NotificationsEffect {
    data class OpenPost(val id: Long) : NotificationsEffect
    data object OpenMatches : NotificationsEffect
    data class OpenModeration(val tab: String = "") : NotificationsEffect
    data object OpenContacts : NotificationsEffect
}

class NotificationsViewModel(private val repo: NotificationRepository) :
    MviViewModel<NotificationsState, NotificationsAction, NotificationsEffect>(NotificationsState()) {
    override fun onAction(action: NotificationsAction) {
        when (action) {
            NotificationsAction.Load -> load()
            NotificationsAction.ReadAll -> launch { repo.markAllRead(); load() }
            is NotificationsAction.Delete -> {
                setState { copy(items = items?.filterNot { it.id == action.id }) }  // ẩn ngay, không chờ mạng
                launch(onError = { e -> setState { copy(error = e.message) }; load() }) { repo.delete(action.id) }
            }
            NotificationsAction.ClearRead -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                repo.clearRead()
                load()
            }
            is NotificationsAction.Open -> {
                val n = action.n
                launch { repo.markRead(n.id) }
                setState { copy(items = items?.map { if (it.id == n.id) it.copy(isRead = true) else it }) }
                when {
                    n.modTab.isNotBlank() -> emit(NotificationsEffect.OpenModeration(n.modTab))
                    n.forReview -> emit(NotificationsEffect.OpenModeration("posts"))
                    n.contactRequestId != null -> emit(NotificationsEffect.OpenContacts)
                    n.kind == "match" || n.kind == "contact" -> emit(NotificationsEffect.OpenMatches)
                    n.postId != null -> emit(NotificationsEffect.OpenPost(n.postId))
                }
            }
        }
    }

    private fun load() = launch(onError = { e -> setState { copy(error = e.message) } }) {
        val list = repo.notifications()
        setState { copy(items = list, error = null) }
    }
}

@Composable
fun NotificationsScreen(
    back: () -> Unit, openPost: (Long) -> Unit, openMatches: () -> Unit, openModeration: (String) -> Unit,
    openContacts: () -> Unit = {},
) {
    val vm = appViewModel { NotificationsViewModel(it.notificationRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    var confirmClear by remember { mutableStateOf(false) }
    LaunchedEffect(Unit) { vm.onAction(NotificationsAction.Load) }
    if (confirmClear) ConfirmDialog(
        "Xóa thông báo đã đọc?", "Xóa ${s.items?.count { it.isRead } ?: 0} thông báo đã đọc. Thông báo chưa đọc được giữ lại.",
        "Xóa", onDismiss = { confirmClear = false },
    ) { confirmClear = false; vm.onAction(NotificationsAction.ClearRead) }
    LaunchedEffect(vm) {
        vm.effects.collect {
            when (it) {
                is NotificationsEffect.OpenPost -> openPost(it.id)
                NotificationsEffect.OpenMatches -> openMatches()
                is NotificationsEffect.OpenModeration -> openModeration(it.tab)
                NotificationsEffect.OpenContacts -> openContacts()
            }
        }
    }
    Scaffold(topBar = {
        TopBar("Thông báo", back) {
            TextButton(onClick = { vm.onAction(NotificationsAction.ReadAll) }) { Text("Đọc hết", color = MaterialTheme.colorScheme.onPrimary) }
        }
    }) { inner ->
        val list = s.items
        if (list == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    OutlinedButton(onClick = openMatches, modifier = Modifier.weight(1f)) { Text("Kết quả khớp") }
                    OutlinedButton(onClick = openContacts, modifier = Modifier.weight(1f)) { Text("Yêu cầu liên hệ") }
                }
                if (list.any { it.isRead }) {
                    TextButton(onClick = { confirmClear = true }, modifier = Modifier.padding(horizontal = 4.dp)) {
                        Text("🗑 Xóa tất cả thông báo đã đọc", color = MaterialTheme.colorScheme.error)
                    }
                }
                ErrorText(s.error)
            }
            if (list.isEmpty()) item { Text("Chưa có thông báo.", Modifier.padding(16.dp)) }
            items(list, key = { it.id }) { n ->
                Card(
                    Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).clickable { vm.onAction(NotificationsAction.Open(n)) },
                    colors = if (n.isRead) CardDefaults.cardColors() else CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
                ) {
                    Row(Modifier.padding(start = 12.dp, top = 4.dp, bottom = 4.dp), verticalAlignment = Alignment.Top) {
                        Column(Modifier.weight(1f).padding(vertical = 8.dp)) {
                            Text(n.title, fontWeight = if (n.isRead) FontWeight.Normal else FontWeight.Bold)
                            if (n.body.isNotBlank()) Text(n.body, style = MaterialTheme.typography.bodySmall)
                            Text(n.createdAt, style = MaterialTheme.typography.labelSmall)
                        }
                        TextButton(onClick = { vm.onAction(NotificationsAction.Delete(n.id)) }) {
                            Text("✕ Xóa", color = MaterialTheme.colorScheme.error)
                        }
                    }
                }
            }
        }
    }
}

// ----------------------------- Kết quả khớp của tôi -----------------------------
data class MyMatchesState(val items: List<MyMatch>? = null, val error: String? = null)

sealed interface MyMatchesAction {
    data object Load : MyMatchesAction
    data class Consent(val id: Long) : MyMatchesAction
}

class MyMatchesViewModel(private val repo: NotificationRepository) : MviViewModel<MyMatchesState, MyMatchesAction, Unit>(MyMatchesState()) {
    override fun onAction(action: MyMatchesAction) {
        when (action) {
            MyMatchesAction.Load -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                val list = repo.myMatches()
                setState { copy(items = list) }
            }
            is MyMatchesAction.Consent -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                val updated = repo.consent(action.id)
                setState { copy(items = items?.map { if (it.id == updated.id) updated else it }) }
            }
        }
    }
}

@Composable
fun MyMatchesScreen(back: () -> Unit, openPost: (Long) -> Unit) {
    val vm = appViewModel { MyMatchesViewModel(it.notificationRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { vm.onAction(MyMatchesAction.Load) }
    Scaffold(topBar = { TopBar("Kết quả khớp", back) }) { inner ->
        val list = s.items
        if (list == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Text(
                    "Đây là GỢI Ý do người kiểm duyệt xác nhận sơ bộ, CHƯA PHẢI kết quả xác minh chính thức. Hãy đối chiếu giấy tờ; " +
                        "xác định ADN là bước cuối cùng, cần cơ quan nhà nước hỗ trợ.",
                    Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall,
                )
                ScamWarning()
                ErrorText(s.error)
            }
            if (list.isEmpty()) item { Text("Chưa có kết quả khớp nào.", Modifier.padding(16.dp)) }
            items(list, key = { it.id }) { m ->
                Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        if (m.myPostTitle.isNotBlank()) Text("Bài của bạn: ${m.myPostTitle}", style = MaterialTheme.typography.labelMedium)
                        Text(m.otherTitle.ifBlank { m.otherName }, style = MaterialTheme.typography.titleMedium)
                        Field("Liệt sĩ", m.otherName); Field("Nơi an táng", m.otherCemetery)
                        Field("Vị trí mộ", m.otherGrave); Field("Nguồn dữ liệu", m.otherSource)
                        if (m.reason.isNotBlank()) Text("Ghi chú: ${m.reason}", style = MaterialTheme.typography.bodySmall)
                        val collected = m.otherContactMode != "owner"  // dữ liệu sưu tầm: chỉ link gốc (luật D11)
                        if (collected) vn.timmolietsi.app.presentation.contact.NextStepsCard(m.nextSteps)
                        Row(Modifier.horizontalScroll(androidx.compose.foundation.rememberScrollState()),
                            horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            m.otherPostId?.let { pid -> OutlinedButton(onClick = { openPost(pid) }) { Text("Xem bài") } }
                            when {
                                collected -> vn.timmolietsi.app.presentation.contact.OriginalLinkButton(m.otherUrl)
                                m.contactShared -> Text("Đã kết nối liên hệ qua người kiểm duyệt.", Modifier.padding(top = 12.dp))
                                m.myConsent -> Text("Bạn đã đồng ý. Đang chờ bên kia.", Modifier.padding(top = 12.dp))
                                else -> Button(onClick = { vm.onAction(MyMatchesAction.Consent(m.id)) }) { Text("Đồng ý kết nối") }
                            }
                        }
                    }
                }
            }
        }
    }
}
