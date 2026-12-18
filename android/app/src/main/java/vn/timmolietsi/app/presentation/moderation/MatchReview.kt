package vn.timmolietsi.app.presentation.moderation

import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.width
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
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
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.CompareRow
import vn.timmolietsi.app.domain.model.MatchDecision
import vn.timmolietsi.app.domain.model.MatchKind
import vn.timmolietsi.app.domain.model.MatchReview
import vn.timmolietsi.app.domain.model.MatchSide
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.usecase.DecideMatchUseCase
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.FlagBadge
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

data class MatchReviewState(val review: MatchReview? = null, val busy: Boolean = false, val error: String? = null)

sealed interface MatchReviewAction {
    data class Load(val id: Long) : MatchReviewAction
    data class Decide(val decision: MatchDecision, val note: String = "") : MatchReviewAction
}

sealed interface MatchReviewEffect {
    data class Toast(val msg: String) : MatchReviewEffect
    data object Done : MatchReviewEffect
}

class MatchReviewViewModel(private val repo: ModerationRepository, private val decide: DecideMatchUseCase) :
    MviViewModel<MatchReviewState, MatchReviewAction, MatchReviewEffect>(MatchReviewState()) {
    override fun onAction(action: MatchReviewAction) {
        when (action) {
            is MatchReviewAction.Load -> launch(onError = { e -> setState { copy(error = e.message) } }) {
                val r = repo.matchReview(action.id)
                setState { copy(review = r) }
            }
            is MatchReviewAction.Decide -> {
                val id = currentState.review?.summary?.id ?: return
                setState { copy(busy = true) }
                launch(onError = { e -> setState { copy(busy = false) }; emit(MatchReviewEffect.Toast(e.message ?: "")) }) {
                    val r = decide(id, action.decision, action.note)
                    setState { copy(review = r, busy = false) }
                    val dup = r.summary.kind == MatchKind.DUPLICATE_RECORDS
                    emit(MatchReviewEffect.Toast(when (action.decision) {
                        MatchDecision.APPROVE -> if (dup) "Đã xác nhận trùng và gộp hồ sơ."
                            else "Đã duyệt (gợi ý). Chưa gộp hồ sơ: bấm \"Xác minh khớp\" khi đã có căn cứ."
                        MatchDecision.APPROVE_AND_NOTIFY -> "Đã duyệt và gửi thông báo (gợi ý, chưa xác minh)."
                        MatchDecision.NOTIFY -> "Đã gửi thông báo."
                        MatchDecision.VERIFY -> "Đã xác minh và gộp vào một hồ sơ liệt sĩ."
                        MatchDecision.REJECT -> "Đã ghi nhận không khớp. Nếu đã gộp thì đã tách hồ sơ; người đã nhận thông báo được báo lại."
                        MatchDecision.CONTACT_SHARED -> "Đã ghi nhận chuyển liên hệ."
                    }))
                    if (action.decision != MatchDecision.APPROVE) emit(MatchReviewEffect.Done)
                }
            }
        }
    }
}

@Composable
fun MatchReviewScreen(id: Long, back: () -> Unit, openPost: (Long) -> Unit, openRecord: (Long) -> Unit) {
    val vm = appViewModel(key = "match-$id") { MatchReviewViewModel(it.moderationRepository, it.decideMatch) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    var rejecting by remember { mutableStateOf(false) }
    var verifying by remember { mutableStateOf(false) }
    LaunchedEffect(id) { vm.onAction(MatchReviewAction.Load(id)) }
    CollectEffects(vm.effects) {
        when (it) {
            is MatchReviewEffect.Toast -> toast(it.msg)
            MatchReviewEffect.Done -> back()
        }
    }
    Scaffold(topBar = { TopBar("Xem xét cặp #$id", back) }) { inner ->
        val r = s.review
        if (r == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        val m = r.summary
        Column(Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(12.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp)) {
            Text("${m.score.toInt()} điểm · ${m.kind.label} · ${statusLabel(m.status)}" + if (m.verified) " · đã xác minh" else "",
                style = MaterialTheme.typography.titleMedium)
            if (m.verified) Text("Căn cứ xác minh: ${m.verifyNote}", style = MaterialTheme.typography.bodySmall)
            else if (m.status in listOf("approved", "notified") && m.kind != MatchKind.DUPLICATE_RECORDS) Text(
                "Mới là GỢI Ý: hai bên chưa gộp hồ sơ. Khi đã đối chiếu nguồn nhà nước / gia đình xác nhận, bấm \"Xác minh khớp\". " +
                    "Nếu liên hệ, đối chiếu thấy sai, bấm \"Không khớp\".",
                style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.secondary)
            Text(m.kind.hint, style = MaterialTheme.typography.bodySmall)
            if (m.llmReason.isNotBlank()) Text("Nhận xét tự động (tham khảo): ${m.llmReason}", style = MaterialTheme.typography.bodySmall)
            SideCard("A", r.a, openPost, openRecord)
            SideCard("B", r.b, openPost, openRecord)
            Text("So sánh từng trường", style = MaterialTheme.typography.titleSmall)
            r.rows.forEach { CompareRowView(it) }
            if (m.status == "notified") {
                Card { Column(Modifier.padding(12.dp)) {
                    Text("Kết nối liên hệ", style = MaterialTheme.typography.titleSmall)
                    Text("Bên A ${if (r.consentA) "đã" else "chưa"} đồng ý · Bên B ${if (r.consentB) "đã" else "chưa"} đồng ý")
                    if (r.contactShared) Text("Đã chuyển liên hệ.")
                } }
            }
            HorizontalDivider()
            Actions(r, s.busy, onDecide = { vm.onAction(MatchReviewAction.Decide(it)) }, onReject = { rejecting = true },
                onVerify = { verifying = true })
        }
    }
    val after = s.review?.summary?.status in listOf("approved", "notified")
    if (rejecting) ReasonDialog(
        if (after) "Không khớp" else "Từ chối cặp này",
        if (after) "Lý do không khớp (VD: gia đình đối chiếu giấy báo tử thấy khác đơn vị). Hồ sơ sẽ được tách, người đã nhận thông báo được báo lại."
        else "Lý do: khác người (khác quê/năm sinh/đơn vị…)",
        if (after) "Xác nhận không khớp" else "Từ chối",
        onDismiss = { rejecting = false }) { rejecting = false; vm.onAction(MatchReviewAction.Decide(MatchDecision.REJECT, it)) }
    if (verifying) ReasonDialog("Xác minh khớp & gộp hồ sơ",
        "Căn cứ xác minh (VD: đối chiếu Cổng thông tin liệt sĩ / Sở LĐ-TB&XH; gia đình xác nhận qua giấy báo tử)",
        "Xác minh", onDismiss = { verifying = false }) { verifying = false; vm.onAction(MatchReviewAction.Decide(MatchDecision.VERIFY, it)) }
}

private fun statusLabel(s: String) = when (s) {
    "pending" -> "Chờ duyệt"; "approved" -> "Đã duyệt"; "rejected" -> "Đã từ chối"; "notified" -> "Đã gửi thông báo"
    "auto_low" -> "Điểm thấp"; else -> s
}

@Composable
private fun Actions(r: MatchReview, busy: Boolean, onDecide: (MatchDecision) -> Unit, onReject: () -> Unit, onVerify: () -> Unit) {
    val st = r.summary.status
    val dup = r.summary.kind == MatchKind.DUPLICATE_RECORDS
    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        if (st in listOf("pending", "auto_low", "rejected")) {
            if (dup) Button(enabled = !busy, onClick = { onDecide(MatchDecision.APPROVE) }) { Text("Xác nhận trùng & gộp") }
            else {
                Button(enabled = !busy, onClick = { onDecide(MatchDecision.APPROVE_AND_NOTIFY) }) { Text("Duyệt & gửi thông báo") }
                OutlinedButton(enabled = !busy, onClick = { onDecide(MatchDecision.APPROVE) }) { Text("Chỉ duyệt") }
            }
        }
        if (st == "approved" && !dup) Button(enabled = !busy, onClick = { onDecide(MatchDecision.NOTIFY) }) { Text("Gửi thông báo") }
        if (st in listOf("approved", "notified") && !r.summary.verified) OutlinedButton(enabled = !busy, onClick = onVerify) {
            Text("Xác minh khớp & gộp hồ sơ")
        }
        if (st == "notified" && !r.contactShared) OutlinedButton(enabled = !busy, onClick = { onDecide(MatchDecision.CONTACT_SHARED) }) {
            Text("Đã chuyển liên hệ")
        }
        if (st != "rejected") TextButton(enabled = !busy, onClick = onReject) {
            Text(if (st in listOf("approved", "notified")) "Không khớp" else "Từ chối", color = MaterialTheme.colorScheme.error)
        }
    }
}

@Composable
private fun SideCard(tag: String, side: MatchSide, openPost: (Long) -> Unit, openRecord: (Long) -> Unit) {
    val uri = LocalUriHandler.current
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                Text("$tag · ${side.label}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                if (side.scam) FlagBadge()
            }
            Text(side.title, style = MaterialTheme.typography.titleSmall)
            Text("Người cung cấp: ${side.author}${side.providerRole.takeIf { it.isNotBlank() }?.let { " ($it)" } ?: ""}",
                style = MaterialTheme.typography.labelSmall)
            if (side.body.isNotBlank()) Text(side.body.take(400), style = MaterialTheme.typography.bodySmall)
            side.extra.forEach { (k, v) -> Field(k, v) }
            if (side.contact.isNotEmpty()) {
                Text("Liên hệ (chỉ kiểm duyệt viên thấy): " + side.contact.values.joinToString(" · "),
                    style = MaterialTheme.typography.bodySmall, color = MaterialTheme.colorScheme.secondary)
            }
            Row {
                TextButton(onClick = { if (side.type == "post") openPost(side.id) else openRecord(side.id) }) { Text("Mở") }
                if (side.sourceUrl.isNotBlank()) TextButton(onClick = { uri.openUri(side.sourceUrl) }) { Text("Trang gốc") }
            }
        }
    }
}

@Composable
private fun CompareRowView(row: CompareRow) {
    val bg = when {
        row.similarity == null -> Color.Transparent
        row.similarity >= 0.85 -> Color(0x331A7F37)
        row.similarity >= 0.5 -> Color(0x339A6700)
        else -> Color(0x33CF222E)
    }
    Row(Modifier.fillMaxWidth().background(bg).padding(6.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Column(Modifier.width(84.dp)) {
            Text(row.label, fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodySmall)
            Text(row.similarity?.let { "${(it * 100).toInt()}%" } ?: "không so", style = MaterialTheme.typography.labelSmall)
        }
        Column(Modifier.weight(1f)) {
            Text(row.a.ifBlank { "—" }, style = MaterialTheme.typography.bodySmall)
            if (row.aNormalized.isNotBlank()) Text(row.aNormalized, style = MaterialTheme.typography.labelSmall, color = Color.Gray)
        }
        Column(Modifier.weight(1f)) {
            Text(row.b.ifBlank { "—" }, style = MaterialTheme.typography.bodySmall)
            if (row.bNormalized.isNotBlank()) Text(row.bNormalized, style = MaterialTheme.typography.labelSmall, color = Color.Gray)
        }
    }
}
