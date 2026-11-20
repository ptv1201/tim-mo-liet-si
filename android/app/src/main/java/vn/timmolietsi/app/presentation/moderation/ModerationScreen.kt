package vn.timmolietsi.app.presentation.moderation

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Tab
import androidx.compose.material3.TabRow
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
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.MatchKind
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.presentation.common.Badge
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.FlagBadge
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

@Composable
fun ModerationScreen(back: () -> Unit, openPost: (Long) -> Unit, openMatch: (Long) -> Unit, openAdmin: () -> Unit) {
    val vm = appViewModel { ModerationViewModel(it.moderationRepository, it.reviewPost, it.currentUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    var rejecting by remember { mutableStateOf<Post?>(null) }
    LaunchedEffect(Unit) { vm.onAction(ModerationAction.Refresh) }
    CollectEffects(vm.effects) { if (it is ModerationEffect.Toast) toast(it.msg) }

    Scaffold(topBar = {
        TopBar("Kiểm duyệt", back) {
            if (s.role.canAdminister) TextButton(onClick = openAdmin) { Text("Người dùng", color = MaterialTheme.colorScheme.onPrimary) }
        }
    }) { inner ->
        Column(Modifier.fillMaxSize().padding(inner)) {
            SummaryRow(s)
            s.matching?.let { MatchingRunCard(it, onCancel = { vm.onAction(ModerationAction.CancelMatching) }) { mode ->
                vm.onAction(ModerationAction.RunMatching(mode))
            } }
            TabRow(selectedTabIndex = s.tab.ordinal) {
                ModTab.entries.forEach { t ->
                    val count = when (t) {
                        ModTab.POSTS -> s.summary.pendingPosts
                        ModTab.MATCHES -> s.summary.pendingMatches
                        ModTab.REPORTS -> s.summary.openReports
                    }
                    Tab(s.tab == t, { vm.onAction(ModerationAction.Tab(t)) }, text = { Text("${t.label} ($count)") })
                }
            }
            when (s.tab) {
                ModTab.POSTS -> LazyColumn(Modifier.fillMaxSize()) {
                    item {
                        Row(Modifier.horizontalScroll(rememberScrollState()).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            listOf("pending" to "Chờ duyệt", "flagged" to "Nghi lừa đảo", "rejected" to "Đã trả về").forEach { (code, label) ->
                                FilterChip(s.postFilter == code, { vm.onAction(ModerationAction.PostFilter(code)) }, label = { Text(label) })
                            }
                        }
                        Text("Kiểm tra thông tin trước khi đưa vào kho tìm kiếm: chính tả, tên địa danh, dấu hiệu lừa đảo.",
                            Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.bodySmall)
                    }
                    if (s.posts.isEmpty() && !s.loading) item { Text("Không còn bài nào.", Modifier.padding(16.dp)) }
                    items(s.posts, key = { it.id }) { p ->
                        PendingPostCard(p, onOpen = { openPost(p.id) },
                            onApprove = { vm.onAction(ModerationAction.ReviewPost(p.id, true, "")) },
                            onReject = { rejecting = p })
                    }
                }
                ModTab.MATCHES -> LazyColumn(Modifier.fillMaxSize()) {
                    item {
                        Row(Modifier.horizontalScroll(rememberScrollState()).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            MatchFilter.entries.forEach { f ->
                                FilterChip(s.matchFilter == f, { vm.onAction(ModerationAction.MatchFilterChanged(f)) }, label = { Text(f.label) })
                            }
                        }
                        Text("${s.matchTotal} cặp · sắp theo điểm cao xuống thấp. Hệ thống chỉ gợi ý; bạn là người chốt.",
                            Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.bodySmall)
                    }
                    if (s.matches.isEmpty() && !s.loading) item { Text("Không có cặp nào.", Modifier.padding(16.dp)) }
                    items(s.matches, key = { it.id }) { m ->
                        Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).clickable { openMatch(m.id) }) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                                    Text("${m.score.toInt()} điểm", fontWeight = FontWeight.Bold,
                                        color = if (m.score >= 80) Color(0xFF1A7F37) else Color(0xFF9A6700))
                                    Badge(m.kind.label, if (m.kind == MatchKind.DUPLICATE_RECORDS) Color(0xFF6E7781) else Color(0xFF0969DA))
                                }
                                Text("A: ${m.aTitle}", maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodySmall)
                                Text("B: ${m.bTitle}", maxLines = 1, overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodySmall)
                            }
                        }
                    }
                }
                ModTab.REPORTS -> LazyColumn(Modifier.fillMaxSize()) {
                    if (s.reports.isEmpty() && !s.loading) item { Text("Không có báo cáo nào đang chờ.", Modifier.padding(16.dp)) }
                    items(s.reports, key = { it.id }) { r ->
                        Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp)) {
                            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                                Text(if (r.targetType == "comment") "Bình luận bị báo cáo" else "Bài bị báo cáo", style = MaterialTheme.typography.labelMedium)
                                Text(r.text, maxLines = 4, overflow = TextOverflow.Ellipsis)
                                Text("Lý do: ${r.reason} – ${r.reporterName}", style = MaterialTheme.typography.bodySmall)
                                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                                    r.postId?.let { pid -> TextButton(onClick = { openPost(pid) }) { Text("Xem") } }
                                    Button(onClick = { vm.onAction(ModerationAction.ResolveReport(r.id, hide = true)) }) { Text("Ẩn nội dung") }
                                    OutlinedButton(onClick = { vm.onAction(ModerationAction.ResolveReport(r.id, hide = false)) }) { Text("Bỏ qua") }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
    rejecting?.let { p ->
        ReasonDialog("Trả bài về để sửa", "Lý do (người đăng sẽ nhận được): thiếu thông tin, sai địa danh, nghi lừa đảo…",
            confirm = "Trả về", onDismiss = { rejecting = null }) { note ->
            rejecting = null
            vm.onAction(ModerationAction.ReviewPost(p.id, false, note))
        }
    }
}

@Composable
private fun SummaryRow(s: ModerationState) {
    val items = listOf(
        "Bài chờ duyệt" to s.summary.pendingPosts, "Cặp chờ xem xét" to s.summary.pendingMatches,
        "Đã duyệt, chưa gửi" to s.summary.approvedUnsent, "Chờ kết nối" to s.summary.contactRequests,
        "Báo cáo" to s.summary.openReports, "Bản ghi chưa xác minh" to s.summary.unverifiedRecords,
    )
    Row(Modifier.horizontalScroll(rememberScrollState()).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items.forEach { (label, n) ->
            Card { Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                Text("$n", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                Text(label, style = MaterialTheme.typography.labelSmall)
            } }
        }
    }
}

@Composable
private fun PendingPostCard(p: Post, onOpen: () -> Unit, onApprove: () -> Unit, onReject: () -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(p.kind.label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                if (p.scamFlag) FlagBadge()
            }
            Text(p.title, style = MaterialTheme.typography.titleMedium)
            Text("${p.author.name} · ${p.posterRole?.label ?: ""} · ${p.createdAt}", style = MaterialTheme.typography.labelSmall)
            Field("Liệt sĩ", p.martyr.name); Field("Quê", p.martyr.hometown); Field("Nghĩa trang", p.grave.cemetery)
            Field("Di vật", p.relics); Field("Lời kể", p.burialStory.take(200))
            if (p.body.isNotBlank()) Text(p.body.take(300), style = MaterialTheme.typography.bodySmall)
            Field("Từ khóa nghi lừa đảo", p.scamKeywords)
            Field("Liên hệ (riêng tư)", p.privateContact)
            if (p.reviewNote.isNotBlank()) Field("Ghi chú trước", p.reviewNote)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onOpen) { Text("Chi tiết") }
                Button(onClick = onApprove) { Text("Duyệt") }
                OutlinedButton(onClick = onReject) { Text("Trả về") }
            }
        }
    }
}

/** Chỉ quản trị viên: chạy quét so khớp theo yêu cầu (thay cho quét tự động định kỳ). */
@Composable
private fun MatchingRunCard(st: vn.timmolietsi.app.domain.model.MatchingRun, onCancel: () -> Unit, onRun: (String) -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 8.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Text("Quét so khớp", style = MaterialTheme.typography.titleSmall)
            val line = when (st.state) {
                "running" -> "Đang quét (${st.modeLabel}) từ ${st.startedAt}… ${st.progress}" +
                    if (st.cancelRequested) " (đang dừng…)" else ""
                "cancelled" -> st.error
                "done" -> "Lần gần nhất: ${st.finishedAt} · ${st.newSuggestions} gợi ý mới/cập nhật"
                "failed" -> "Lần gần nhất lỗi: ${st.error}"
                else -> "Chưa quét lần nào"
            }
            Text(line, style = MaterialTheme.typography.bodySmall)
            Text("Việc chờ quét: ${st.pendingTotal} (bài mới duyệt, bình luận, bản ghi vừa nhập…)",
                style = MaterialTheme.typography.bodySmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Button(enabled = !st.isRunning, onClick = { onRun("quick") }) { Text("Quét nhanh") }
                OutlinedButton(enabled = !st.isRunning, onClick = { onRun("deep") }) { Text("Quét kỹ") }
                if (st.isRunning) androidx.compose.material3.TextButton(enabled = !st.cancelRequested, onClick = onCancel) { Text("Dừng") }
                if (st.isRunning) androidx.compose.material3.CircularProgressIndicator(Modifier.padding(start = 4.dp).size(24.dp))
            }
        }
    }
}
