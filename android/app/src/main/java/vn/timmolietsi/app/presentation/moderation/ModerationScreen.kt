package vn.timmolietsi.app.presentation.moderation

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.lazy.LazyListScope
import androidx.compose.foundation.lazy.LazyListState
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.lazy.rememberLazyListState
import androidx.compose.foundation.rememberScrollState
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.Checkbox
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.DatePickerDialog
import androidx.compose.material3.DateRangePicker
import androidx.compose.material3.ExperimentalMaterial3Api
import androidx.compose.material3.ExtendedFloatingActionButton
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.ScrollableTabRow
import androidx.compose.material3.Tab
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.material3.rememberDateRangePickerState
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.derivedStateOf
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import kotlinx.coroutines.launch
import vn.timmolietsi.app.domain.model.ContactParty
import vn.timmolietsi.app.domain.model.ContactTargetType
import vn.timmolietsi.app.domain.model.MatchKind
import vn.timmolietsi.app.domain.model.ModContactRequest
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.presentation.common.Badge
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.FlagBadge
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster
import java.time.Instant
import java.time.ZoneOffset

@Composable
fun ModerationScreen(
    back: () -> Unit, openPost: (Long) -> Unit, openMatch: (Long) -> Unit, openAdmin: () -> Unit,
    openDataUpdate: () -> Unit = {}, openRecord: (Long) -> Unit = {}, initialTab: String? = null,
) {
    val vm = appViewModel(key = "moderation-${initialTab ?: ""}") {
        ModerationViewModel(it.moderationRepository, it.reviewPost, it.currentUser, ModTab.of(initialTab))
    }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    var rejecting by remember { mutableStateOf<Post?>(null) }
    var deleting by remember { mutableStateOf<Post?>(null) }
    var contactAct by remember { mutableStateOf<Pair<ModContactRequest, String>?>(null) }
    val listState = rememberLazyListState()
    val scope = rememberCoroutineScope()
    LaunchedEffect(Unit) { vm.onAction(ModerationAction.Refresh) }
    CollectEffects(vm.effects) { if (it is ModerationEffect.Toast) toast(it.msg) }
    // Đổi tab / bộ lọc: quay về đầu danh sách
    LaunchedEffect(s.tab, s.postFilter, s.matchFilter, s.contactFilter, s.dateFilter) { listState.scrollToItem(0) }
    // Gần cuối danh sách thì tự tải trang tiếp
    val nearEnd by remember {
        derivedStateOf {
            val info = listState.layoutInfo
            info.totalItemsCount > 0 && (info.visibleItemsInfo.lastOrNull()?.index ?: 0) >= info.totalItemsCount - 3
        }
    }
    LaunchedEffect(nearEnd, s.canLoadMore) { if (nearEnd && s.canLoadMore) vm.onAction(ModerationAction.LoadMore) }
    val showTop by remember { derivedStateOf { listState.firstVisibleItemIndex > 4 } }

    Scaffold(
        topBar = {
            TopBar("Kiểm duyệt", back) {
                if (s.role.canAdminister) {
                    TextButton(onClick = openDataUpdate) { Text("📥 Dữ liệu", color = MaterialTheme.colorScheme.onPrimary) }
                    TextButton(onClick = openAdmin) { Text("Người dùng", color = MaterialTheme.colorScheme.onPrimary) }
                }
            }
        },
        floatingActionButton = {
            if (showTop) ExtendedFloatingActionButton(onClick = { scope.launch { listState.animateScrollToItem(0) } }) {
                Text("⬆ Lên đầu trang")
            }
        },
    ) { inner ->
        LazyColumn(Modifier.fillMaxSize().padding(inner), state = listState) {
            item { SummaryRow(s) { vm.onAction(ModerationAction.Tab(it)) } }
            s.matching?.let { st ->
                item {
                    MatchingRunCard(st, onCancel = { vm.onAction(ModerationAction.CancelMatching) }) { mode ->
                        vm.onAction(ModerationAction.RunMatching(mode))
                    }
                }
            }
            item {
                ScrollableTabRow(selectedTabIndex = s.tab.ordinal, edgePadding = 8.dp) {
                    ModTab.entries.forEach { t ->
                        val count = when (t) {
                            ModTab.POSTS -> s.summary.pendingPosts
                            ModTab.MATCHES -> s.summary.pendingMatches
                            ModTab.CONTACTS -> s.summary.contactWaiting
                            ModTab.REPORTS -> s.summary.openReports
                        }
                        Tab(s.tab == t, { vm.onAction(ModerationAction.Tab(t)) }, text = { Text("${t.label} ($count)") })
                    }
                }
                DateFilterRow(s.dateFilter, dateLabel(s.tab)) { vm.onAction(ModerationAction.DateFilterChanged(it)) }
            }
            when (s.tab) {
                ModTab.POSTS -> postsTab(s, vm::onAction, openPost, onReject = { rejecting = it }, onDelete = { deleting = it })
                ModTab.MATCHES -> matchesTab(s, vm::onAction, openMatch)
                ModTab.CONTACTS -> contactsTab(s, vm::onAction, openPost, openRecord) { r, act -> contactAct = r to act }
                ModTab.REPORTS -> reportsTab(s, vm::onAction, openPost)
            }
            item { ListFooter(s) { vm.onAction(ModerationAction.LoadMore) } }
        }
    }
    rejecting?.let { p ->
        ReasonDialog("Trả bài về để sửa", "Lý do (người đăng nhận được NGAY trong mục Thông báo): thiếu thông tin, " +
            "sai địa danh, nghi lừa đảo… Người đăng sửa xong, bài tự quay lại hàng chờ duyệt.",
            confirm = "Trả về", onDismiss = { rejecting = null }) { note ->
            rejecting = null
            vm.onAction(ModerationAction.ReviewPost(p.id, false, note))
        }
    }
    deleting?.let { p ->
        ReasonDialog("Xóa hẳn bài “${p.title.take(50)}”?",
            "Không khôi phục được. Người đăng sẽ nhận lý do. Dùng cho bài rác, bài thử, bài trả về lâu không sửa.",
            confirm = "Xóa bài", onDismiss = { deleting = null }) { note ->
            deleting = null
            vm.onAction(ModerationAction.DeletePost(p.id, note))
        }
    }
    contactAct?.let { (r, act) ->
        ContactActDialog(r, act, onDismiss = { contactAct = null }) { note, consent ->
            contactAct = null
            vm.onAction(ModerationAction.ActContact(r.id, act, note, consent))
        }
    }
}

private fun dateLabel(tab: ModTab) = if (tab == ModTab.MATCHES) "Ngày cập nhật" else "Ngày đăng / gửi"

// ----------------------------------------------------------------- các tab
private fun LazyListScope.postsTab(
    s: ModerationState, on: (ModerationAction) -> Unit, openPost: (Long) -> Unit,
    onReject: (Post) -> Unit, onDelete: (Post) -> Unit,
) {
    item {
        ChipRow(listOf("pending" to "Chờ duyệt", "flagged" to "Nghi lừa đảo", "rejected" to "Đã trả về"), s.postFilter) {
            on(ModerationAction.PostFilter(it))
        }
        Text(
            when (s.postFilter) {
                "rejected" -> "Bài đã trả về: người đăng đã nhận lý do qua thông báo ngay lúc trả về. Bài nằm đây chờ " +
                    "người đăng sửa; sửa xong bài tự quay lại \"Chờ duyệt\". Bài rác / bài thử thì bấm Xóa."
                else -> "Kiểm tra thông tin trước khi đưa vào kho tìm kiếm: chính tả, tên địa danh, dấu hiệu lừa đảo."
            } + countLine(s.posts.items.size, s.posts.total, "bài"),
            Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.bodySmall,
        )
    }
    if (s.posts.items.isEmpty() && !s.loading) item { Text("Không có bài nào.", Modifier.padding(16.dp)) }
    items(s.posts.items, key = { "p" + it.id }) { p ->
        PendingPostCard(p, rejectedView = s.postFilter == "rejected", canDeleteFlagged = s.postFilter == "flagged",
            onOpen = { openPost(p.id) }, onApprove = { on(ModerationAction.ReviewPost(p.id, true, "")) },
            onReject = { onReject(p) }, onDelete = { onDelete(p) })
    }
}

private fun LazyListScope.matchesTab(s: ModerationState, on: (ModerationAction) -> Unit, openMatch: (Long) -> Unit) {
    item {
        ChipRow(MatchFilter.entries.map { it.name to it.label }, s.matchFilter.name) {
            on(ModerationAction.MatchFilterChanged(MatchFilter.valueOf(it)))
        }
        Text("Sắp theo điểm cao xuống thấp. Hệ thống chỉ gợi ý; bạn là người chốt." +
            countLine(s.matches.items.size, s.matches.total, "cặp"),
            Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.bodySmall)
    }
    if (s.matches.items.isEmpty() && !s.loading) item { Text("Không có cặp nào.", Modifier.padding(16.dp)) }
    items(s.matches.items, key = { "m" + it.id }) { m ->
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

private fun LazyListScope.contactsTab(
    s: ModerationState, on: (ModerationAction) -> Unit, openPost: (Long) -> Unit, openRecord: (Long) -> Unit,
    act: (ModContactRequest, String) -> Unit,
) {
    item {
        ChipRow(listOf("waiting_mod" to "Chờ chuyển", "all" to "Tất cả"), s.contactFilter) { on(ModerationAction.ContactFilter(it)) }
        Text("Người tìm bấm \"Liên hệ\" trên kết quả tìm kiếm. Bạn thấy liên hệ riêng tư của hai bên để kết nối. " +
            "Bấm \"Đã chuyển liên hệ\" thì hai bên nhận được liên lạc của nhau qua thông báo." +
            countLine(s.contacts.items.size, s.contacts.total, "yêu cầu"),
            Modifier.padding(horizontal = 12.dp), style = MaterialTheme.typography.bodySmall)
    }
    if (s.contacts.items.isEmpty() && !s.loading) item { Text("Không có yêu cầu nào.", Modifier.padding(16.dp)) }
    items(s.contacts.items, key = { "c" + it.id }) { r ->
        ContactRequestCard(r, onOpen = {
            if (r.targetType == ContactTargetType.POST) openPost(r.targetId) else openRecord(r.targetId)
        }, act = { a -> act(r, a) })
    }
}

private fun LazyListScope.reportsTab(s: ModerationState, on: (ModerationAction) -> Unit, openPost: (Long) -> Unit) {
    item { Text(countLine(s.reports.items.size, s.reports.total, "báo cáo").trim(), Modifier.padding(12.dp),
        style = MaterialTheme.typography.bodySmall) }
    if (s.reports.items.isEmpty() && !s.loading) item { Text("Không có báo cáo nào đang chờ.", Modifier.padding(16.dp)) }
    items(s.reports.items, key = { "r" + it.id }) { r ->
        Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp)) {
            Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                Text(if (r.targetType == "comment") "Bình luận bị báo cáo" else "Bài bị báo cáo", style = MaterialTheme.typography.labelMedium)
                Text(r.text, maxLines = 4, overflow = TextOverflow.Ellipsis)
                Text("Lý do: ${r.reason} – ${r.reporterName}", style = MaterialTheme.typography.bodySmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    r.postId?.let { pid -> TextButton(onClick = { openPost(pid) }) { Text("Xem") } }
                    Button(onClick = { on(ModerationAction.ResolveReport(r.id, hide = true)) }) { Text("Ẩn nội dung") }
                    OutlinedButton(onClick = { on(ModerationAction.ResolveReport(r.id, hide = false)) }) { Text("Bỏ qua") }
                }
            }
        }
    }
}

private fun countLine(shown: Int, total: Int, unit: String) =
    if (total == 0) "" else " Đang hiện $shown/$total $unit."

// ----------------------------------------------------------------- thành phần
@Composable
private fun ChipRow(options: List<Pair<String, String>>, selected: String, onSelect: (String) -> Unit) {
    Row(Modifier.horizontalScroll(rememberScrollState()).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        options.forEach { (code, label) -> FilterChip(selected == code, { onSelect(code) }, label = { Text(label) }) }
    }
}

/** Lọc theo ngày: các mốc nhanh + chọn khoảng ngày trên lịch. */
@OptIn(ExperimentalMaterial3Api::class)
@Composable
private fun DateFilterRow(current: DateFilter, label: String, onChange: (DateFilter) -> Unit) {
    var picking by remember { mutableStateOf(false) }
    val presets = listOf(DateFilter(), DateFilter.lastDays("Hôm nay", 1), DateFilter.lastDays("7 ngày qua", 7),
        DateFilter.lastDays("30 ngày qua", 30))
    Row(Modifier.horizontalScroll(rememberScrollState()).padding(horizontal = 8.dp),
        horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
        Text("$label:", style = MaterialTheme.typography.labelMedium)
        presets.forEach { p -> FilterChip(current.label == p.label, { onChange(p) }, label = { Text(p.label) }) }
        val custom = presets.none { it.label == current.label }
        FilterChip(custom, { picking = true }, label = { Text(if (custom) "📅 ${current.label}" else "📅 Chọn ngày…") })
    }
    if (!picking) return
    val state = rememberDateRangePickerState()
    DatePickerDialog(
        onDismissRequest = { picking = false },
        confirmButton = {
            TextButton(enabled = state.selectedStartDateMillis != null, onClick = {
                fun d(ms: Long) = Instant.ofEpochMilli(ms).atZone(ZoneOffset.UTC).toLocalDate()
                val from = d(state.selectedStartDateMillis!!)
                onChange(DateFilter.range(from, state.selectedEndDateMillis?.let(::d) ?: from))
                picking = false
            }) { Text("Lọc") }
        },
        dismissButton = { TextButton(onClick = { picking = false }) { Text("Hủy") } },
    ) {
        DateRangePicker(state, Modifier.weight(1f), title = { Text("Chọn từ ngày – đến ngày", Modifier.padding(16.dp)) })
    }
}

@Composable
private fun ListFooter(s: ModerationState, loadMore: () -> Unit) {
    Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
        when {
            s.loading || s.loadingMore -> CircularProgressIndicator(Modifier.size(28.dp))
            s.canLoadMore -> OutlinedButton(onClick = loadMore) { Text("Tải thêm") }
            else -> Text("— Hết danh sách —", style = MaterialTheme.typography.labelSmall)
        }
    }
}

@Composable
private fun SummaryRow(s: ModerationState, openTab: (ModTab) -> Unit) {
    val items = listOf(
        Triple("Bài chờ duyệt", s.summary.pendingPosts, ModTab.POSTS),
        Triple("Cặp chờ xem xét", s.summary.pendingMatches, ModTab.MATCHES),
        Triple("Liên hệ chờ chuyển", s.summary.contactWaiting, ModTab.CONTACTS),
        Triple("Đã duyệt, chưa gửi", s.summary.approvedUnsent, ModTab.MATCHES),
        Triple("Báo cáo", s.summary.openReports, ModTab.REPORTS),
        Triple("Bản ghi chưa xác minh", s.summary.unverifiedRecords, null),
    )
    Row(Modifier.horizontalScroll(rememberScrollState()).padding(8.dp), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
        items.forEach { (label, n, tab) ->
            Card(Modifier.clickable(enabled = tab != null) { tab?.let(openTab) }) {
                Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                    Text("$n", style = MaterialTheme.typography.titleLarge, fontWeight = FontWeight.Bold)
                    Text(label, style = MaterialTheme.typography.labelSmall)
                }
            }
        }
    }
}

@Composable
private fun PendingPostCard(
    p: Post, rejectedView: Boolean, canDeleteFlagged: Boolean,
    onOpen: () -> Unit, onApprove: () -> Unit, onReject: () -> Unit, onDelete: () -> Unit,
) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(p.kind.label, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                if (p.scamFlag) FlagBadge()
                if (p.images.isNotEmpty()) Text("${p.images.size} ảnh", style = MaterialTheme.typography.labelSmall)
            }
            Text(p.title, style = MaterialTheme.typography.titleMedium)
            Text("${p.author.name} · ${p.posterRole?.label ?: ""} · đăng ${p.createdAt}", style = MaterialTheme.typography.labelSmall)
            Field("Liệt sĩ", p.martyr.name); Field("Quê", p.martyr.hometown); Field("Nghĩa trang", p.grave.cemetery)
            Field("Di vật", p.relics); Field("Lời kể", p.burialStory.take(200))
            if (p.body.isNotBlank()) Text(p.body.take(300), style = MaterialTheme.typography.bodySmall)
            Field("Từ khóa nghi lừa đảo", p.scamKeywords)
            Field("Liên hệ (riêng tư)", p.privateContact)
            if (rejectedView) {
                Card(colors = CardDefaults.cardColors(containerColor = Color(0xFFFFF4E5))) {
                    Column(Modifier.padding(8.dp)) {
                        Text("Đã trả về${if (p.reviewedAt.isNotBlank()) " lúc ${p.reviewedAt}" else ""}. " +
                            if (p.externalSource.isNotBlank()) "Bài nhập từ Facebook, không có người đăng trong app để sửa " +
                                "(nên Xóa nếu không dùng). Lý do:"
                            else "Người đăng đã nhận thông báo kèm lý do:", style = MaterialTheme.typography.labelMedium,
                            color = Color(0xFF7A4100))
                        Text(p.reviewNote.ifBlank { "(không ghi)" }, color = Color(0xFF7A4100))
                    }
                }
            } else if (p.reviewNote.isNotBlank()) Field("Ghi chú kiểm duyệt", p.reviewNote)
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onOpen) { Text("Chi tiết") }
                if (rejectedView) {
                    OutlinedButton(onClick = onDelete) { Text("🗑 Xóa bài", color = MaterialTheme.colorScheme.error) }
                } else {
                    Button(onClick = onApprove) { Text("Duyệt") }
                    OutlinedButton(onClick = onReject) { Text("Trả về") }
                    if (canDeleteFlagged) TextButton(onClick = onDelete) { Text("Xóa", color = MaterialTheme.colorScheme.error) }
                }
            }
        }
    }
}

@Composable
private fun Party(title: String, p: ContactParty) {
    Text("$title: ${p.name}", fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
    if (p.lines.isEmpty()) Text("  (không có thông tin liên lạc)", style = MaterialTheme.typography.bodySmall)
    p.lines.forEach { Text("  $it", style = MaterialTheme.typography.bodyMedium) }
}

@Composable
private fun ContactRequestCard(r: ModContactRequest, onOpen: () -> Unit, act: (String) -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Badge(if (r.kind == "verify") "Nhờ xác minh" else "Kết nối liên hệ",
                    if (r.kind == "verify") Color(0xFF8250DF) else Color(0xFF0969DA))
                Text("#${r.id} · ${r.statusLabel} · ${r.createdAt}", style = MaterialTheme.typography.labelSmall)
            }
            Text("Về: ${r.targetTitle}", style = MaterialTheme.typography.titleMedium)
            Field("Lời nhắn", r.message)
            Party("Người tìm", r.requester)
            Party(if (r.targetType == ContactTargetType.RECORD) "Người cung cấp" else "Người đăng", r.owner)
            val hint = when {
                r.kind == "verify" -> "Bản ghi không có người cung cấp. Đối chiếu với nghĩa trang / Sở Nội vụ rồi gửi kết quả."
                r.isExternalPost -> "Bài nhập từ Facebook: nhắn người đăng qua bài gốc, hỏi họ có đồng ý cho số không; " +
                    "ghi cách liên hệ họ cho phép vào ghi chú khi chuyển."
                r.needsProviderConsent -> "Người cung cấp không có tài khoản: gọi/nhắn hỏi và được họ ĐỒNG Ý trước khi chuyển."
                r.ownerAccepted -> "Người đăng đã đồng ý kết nối. Bấm \"Đã chuyển liên hệ\": hai bên nhận liên lạc của nhau."
                else -> ""
            }
            if (hint.isNotBlank()) Text(hint, style = MaterialTheme.typography.bodySmall, color = Color(0xFF7A4100))
            if (r.modNote.isNotBlank()) Field("Ghi chú kiểm duyệt", r.modNote)
            Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                TextButton(onClick = onOpen) { Text(if (r.targetType == ContactTargetType.POST) "Xem bài" else "Xem bản ghi") }
                if (r.status == "waiting_mod") {
                    if (r.kind == "verify") Button(onClick = { act("answered") }) { Text("Gửi kết quả xác minh") }
                    else Button(onClick = { act("forwarded") }) { Text("Đã chuyển liên hệ") }
                    OutlinedButton(onClick = { act("closed") }) { Text("Đóng") }
                }
            }
        }
    }
}

@Composable
private fun ContactActDialog(r: ModContactRequest, act: String, onDismiss: () -> Unit, onSubmit: (String, Boolean) -> Unit) {
    var note by remember { mutableStateOf("") }
    var consent by remember { mutableStateOf(false) }
    val needConsent = act == "forwarded" && r.needsProviderConsent
    val noteRequired = act != "forwarded" || r.isExternalPost
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(when (act) { "forwarded" -> "Chuyển liên hệ #${r.id}"; "answered" -> "Kết quả xác minh"; else -> "Đóng yêu cầu" }) },
        text = {
            Column(verticalArrangement = Arrangement.spacedBy(8.dp)) {
                Text(when (act) {
                    "forwarded" -> if (r.isExternalPost) "Ghi cách liên hệ người đăng cho phép chuyển (VD số Zalo họ đồng ý cho)."
                        else "Người tìm nhận liên lạc của ${if (r.targetType == ContactTargetType.RECORD) "người cung cấp" else "người đăng"}" +
                        " và ngược lại. Ghi chú (không bắt buộc) gửi kèm cho người tìm."
                    "answered" -> "Kết quả gửi cho người hỏi (VD: đã gọi BQL nghĩa trang, mộ ở hàng 3 lô B…)."
                    else -> "Lý do đóng, gửi cho người hỏi (VD: người cung cấp không đồng ý, không liên lạc được)."
                }, style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(note, { note = it }, Modifier.fillMaxWidth(), minLines = 2,
                    label = { Text(if (noteRequired) "Ghi chú (bắt buộc)" else "Ghi chú") })
                if (needConsent) Row(verticalAlignment = Alignment.CenterVertically) {
                    Checkbox(consent, { consent = it })
                    Text("Tôi đã hỏi và người cung cấp ĐỒNG Ý chuyển liên hệ", style = MaterialTheme.typography.bodySmall)
                }
            }
        },
        confirmButton = {
            TextButton(enabled = (!noteRequired || note.isNotBlank()) && (!needConsent || consent),
                onClick = { onSubmit(note.trim(), consent) }) { Text("Xác nhận") }
        },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Hủy") } },
    )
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
                if (st.isRunning) TextButton(enabled = !st.cancelRequested, onClick = onCancel) { Text("Dừng") }
                if (st.isRunning) CircularProgressIndicator(Modifier.padding(start = 4.dp).size(24.dp))
            }
        }
    }
}
