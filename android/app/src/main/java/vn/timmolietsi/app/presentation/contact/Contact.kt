package vn.timmolietsi.app.presentation.contact

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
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
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.ContactRequest
import vn.timmolietsi.app.domain.model.ContactTarget
import vn.timmolietsi.app.domain.repository.ContactRepository
import vn.timmolietsi.app.domain.usecase.SendContactRequestUseCase
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

// ----------------------------- Gửi yêu cầu liên hệ (nút trên chi tiết bài / bản ghi) -----------------------------
data class SendContactState(val open: Boolean = false, val sending: Boolean = false, val error: String? = null,
                            val sent: Boolean = false)

sealed interface SendContactAction {
    data object Open : SendContactAction
    data object Close : SendContactAction
    data class Send(val target: ContactTarget, val message: String, val myContact: String, val verify: Boolean = false) :
        SendContactAction
}

class SendContactViewModel(private val send: SendContactRequestUseCase) :
    MviViewModel<SendContactState, SendContactAction, String>(SendContactState()) {
    override fun onAction(action: SendContactAction) {
        when (action) {
            SendContactAction.Open -> setState { copy(open = true, error = null) }
            SendContactAction.Close -> setState { copy(open = false) }
            is SendContactAction.Send -> {
                setState { copy(sending = true, error = null) }
                launch(onError = { e -> setState { copy(sending = false, error = e.message) } }) {
                    val r = send(action.target, action.message, action.myContact, action.verify)
                    setState { copy(sending = false, open = false, sent = true) }
                    emit(when {
                        r.kind == "verify" -> "Đã gửi. Người kiểm duyệt sẽ đối chiếu và báo kết quả cho bạn."
                        r.status == "waiting_owner" -> "Đã gửi. Người đăng sẽ được hỏi ý kiến trước khi kết nối."
                        else -> "Đã gửi. Người kiểm duyệt sẽ hỏi người cung cấp có đồng ý kết nối không."
                    })
                }
            }
        }
    }
}

/**
 * Nút "Liên hệ người cung cấp" cho kết quả tìm kiếm. Không hiện số điện thoại của ai: yêu cầu đi qua
 * người đăng (đồng ý/từ chối) và người kiểm duyệt (chuyển liên hệ), đúng luật D07, D10.
 */
@Composable
fun ContactButton(target: ContactTarget, verify: Boolean = false) {
    val vm = appViewModel(key = "contact-${target.type}-${target.id}") { SendContactViewModel(it.sendContact) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    CollectEffects(vm.effects) { toast(it) }
    OutlinedButton(enabled = !s.sent, onClick = { vm.onAction(SendContactAction.Open) }) {
        Text(when {
            s.sent -> "Đã gửi yêu cầu"
            verify -> "Nhờ kiểm duyệt hỗ trợ xác minh"
            else -> "Liên hệ người cung cấp"
        })
    }
    if (!s.open) return
    var message by remember { mutableStateOf("") }
    var myContact by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = { vm.onAction(SendContactAction.Close) },
        title = { Text((if (verify) "Nhờ xác minh “" else "Liên hệ về “") + target.title.take(60) + "”") },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(
                    if (verify) "Bản ghi này không có người cung cấp để kết nối. Người kiểm duyệt sẽ giúp đối chiếu với "
                        + "nghĩa trang / cơ quan chức năng và báo kết quả cho bạn."
                    else "Số điện thoại hai bên không hiện công khai. Người kiểm duyệt sẽ chuyển liên hệ khi người cung cấp đồng ý.",
                    style = MaterialTheme.typography.bodySmall,
                )
                OutlinedTextField(message, { message = it }, Modifier.fillMaxWidth(), minLines = 3,
                    label = { Text("Lời nhắn: bạn là ai, quan hệ với liệt sĩ") })
                OutlinedTextField(myContact, { myContact = it }, Modifier.fillMaxWidth(), singleLine = true,
                    label = { Text("SĐT/Zalo của bạn (chỉ chuyển cho bên kia khi họ đồng ý)") })
                ErrorText(s.error)
            }
        },
        confirmButton = {
            TextButton(enabled = !s.sending, onClick = { vm.onAction(SendContactAction.Send(target, message, myContact, verify)) }) {
                Text("Gửi")
            }
        },
        dismissButton = { TextButton(onClick = { vm.onAction(SendContactAction.Close) }) { Text("Hủy") } },
    )
}

/**
 * Dữ liệu sưu tầm (bản ghi nguoiduado / chinhsachquandoi, bài nhập từ nhóm Facebook): không có yêu cầu liên hệ,
 * chỉ mở bài/trang gốc để người tìm tự liên hệ với người đăng ở đó (luật D11).
 */
@Composable
fun OriginalLinkButton(url: String, filled: Boolean = false) {
    if (url.isBlank()) return
    val uri = androidx.compose.ui.platform.LocalUriHandler.current
    val label = when {
        "/posts/" in url || "/permalink/" in url -> "🔗 Xem bài gốc trên Facebook"
        "facebook.com/groups" in url -> "🔗 Mở nhóm Facebook (tìm bài theo tên)"
        else -> "🔗 Mở trang gốc"
    }
    if (filled) Button(onClick = { uri.openUri(url) }) { Text(label) }
    else OutlinedButton(onClick = { uri.openUri(url) }) { Text(label) }
}

/** Bản ghi chỉ có thông tin mộ: thân nhân tự làm gì tiếp (luật D11). */
@Composable
fun NextStepsCard(steps: List<String>) {
    if (steps.isEmpty()) return
    Card(Modifier.fillMaxWidth().padding(vertical = 8.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Bước tiếp theo", style = MaterialTheme.typography.titleSmall)
            Text("Dữ liệu này do quản trị viên sưu tầm, không có người trong ứng dụng để kết nối. "
                + "Nếu có trang gốc, hãy mở trang gốc để liên hệ trực tiếp.",
                style = MaterialTheme.typography.bodySmall)
            steps.forEachIndexed { i, s -> Text("${i + 1}. $s", style = MaterialTheme.typography.bodyMedium) }
        }
    }
}

// ----------------------------- Danh sách yêu cầu liên hệ -----------------------------
data class ContactListState(val box: String = "received", val items: List<ContactRequest>? = null, val error: String? = null)

sealed interface ContactListAction {
    data class Load(val box: String) : ContactListAction
    data class Respond(val id: Long, val accept: Boolean) : ContactListAction
}

class ContactListViewModel(private val repo: ContactRepository) :
    MviViewModel<ContactListState, ContactListAction, Unit>(ContactListState()) {
    override fun onAction(action: ContactListAction) {
        when (action) {
            is ContactListAction.Load -> {
                setState { copy(box = action.box, items = null, error = null) }
                launch(onError = { e -> setState { copy(error = e.message) } }) {
                    val list = repo.list(action.box)
                    setState { copy(items = list) }
                }
            }
            is ContactListAction.Respond -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                val r = repo.respond(action.id, action.accept)
                setState { copy(items = items?.map { if (it.id == r.id) r else it }) }
            }
        }
    }
}

@Composable
fun ContactRequestsScreen(back: () -> Unit, openPost: (Long) -> Unit, openRecord: (Long) -> Unit) {
    val vm = appViewModel { ContactListViewModel(it.contactRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    LaunchedEffect(Unit) { vm.onAction(ContactListAction.Load(s.box)) }
    Scaffold(topBar = { TopBar("Yêu cầu liên hệ", back) }) { inner ->
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Row(Modifier.padding(12.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(s.box == "received", { vm.onAction(ContactListAction.Load("received")) }, label = { Text("Gửi đến bài của tôi") })
                    FilterChip(s.box == "sent", { vm.onAction(ContactListAction.Load("sent")) }, label = { Text("Tôi đã gửi") })
                }
                ScamWarning()
                ErrorText(s.error)
            }
            val list = s.items
            if (list == null) { item { if (s.error == null) Loading() }; return@LazyColumn }
            if (list.isEmpty()) item { Text("Chưa có yêu cầu nào.", Modifier.padding(16.dp)) }
            items(list, key = { it.id }) { r ->
                Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        Text(r.target.title, style = MaterialTheme.typography.titleMedium)
                        Text(listOf(r.kindLabel, r.statusLabel).filter { it.isNotBlank() }.joinToString(" · "),
                            style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                        if (r.direction == "received") Field("Người gửi", r.requesterName)
                        Field("Lời nhắn", r.message)
                        if (r.sharedContact.isNotBlank()) {
                            Card(colors = androidx.compose.material3.CardDefaults.cardColors(containerColor = androidx.compose.ui.graphics.Color(0xFFDAFBE1))) {
                                Column(Modifier.padding(8.dp)) {
                                    Text(if (r.direction == "sent") "Liên hệ người cung cấp:" else "Liên hệ người muốn kết nối:",
                                        style = MaterialTheme.typography.labelMedium)
                                    Text(r.sharedContact, style = MaterialTheme.typography.titleSmall)
                                    Text("Không chuyển tiền, đặt cọc cho bất kỳ ai.", style = MaterialTheme.typography.bodySmall)
                                }
                            }
                        }
                        Field("Ghi chú kiểm duyệt", r.modNote)
                        Text(r.createdAt, style = MaterialTheme.typography.labelSmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            TextButton(onClick = {
                                if (r.target.type == vn.timmolietsi.app.domain.model.ContactTargetType.POST) openPost(r.target.id)
                                else openRecord(r.target.id)
                            }) { Text("Xem") }
                            if (r.canRespond) {
                                Button(onClick = { vm.onAction(ContactListAction.Respond(r.id, true)) }) { Text("Đồng ý kết nối") }
                                OutlinedButton(onClick = { vm.onAction(ContactListAction.Respond(r.id, false)) }) { Text("Từ chối") }
                            }
                        }
                    }
                }
            }
        }
    }
}
