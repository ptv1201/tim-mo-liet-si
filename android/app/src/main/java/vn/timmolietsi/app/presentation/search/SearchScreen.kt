package vn.timmolietsi.app.presentation.search

import androidx.compose.foundation.clickable
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.contentDescription
import kotlinx.coroutines.launch
import androidx.compose.foundation.lazy.itemsIndexed
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Card
import androidx.compose.material3.CardDefaults
import androidx.compose.material3.ExtendedFloatingActionButton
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
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.MartyrRecord
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.domain.model.SearchItem
import vn.timmolietsi.app.domain.model.SourceFilter
import vn.timmolietsi.app.presentation.common.Badge as LabelBadge
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.FlagBadge
import vn.timmolietsi.app.presentation.common.Picker
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel

@Composable
fun SearchScreen(
    openPost: (Long) -> Unit,
    openRecord: (Long) -> Unit,
    createPost: () -> Unit,
    openNotifications: () -> Unit,
    openModeration: () -> Unit,
    openProfile: () -> Unit,
    onSessionExpired: () -> Unit,
) {
    val vm = appViewModel {
        SearchViewModel(it.search, it.searchRepository, it.currentUser, it.notificationRepository, it.moderationRepository)
    }
    val s by vm.state.collectAsStateWithLifecycle()
    // Mỗi lần màn hình hiện lại (mở app, quay lại từ nền): làm mới số liệu, và tải lại danh sách nếu đã cũ
    androidx.lifecycle.compose.LifecycleEventEffect(androidx.lifecycle.Lifecycle.Event.ON_RESUME) {
        vm.onAction(SearchAction.Start)
    }
    CollectEffects(vm.effects) { if (it == SearchEffect.SessionExpired) onSessionExpired() }

    val listState = androidx.compose.foundation.lazy.rememberLazyListState()
    val scope = androidx.compose.runtime.rememberCoroutineScope()
    val showTop by androidx.compose.runtime.remember { androidx.compose.runtime.derivedStateOf { listState.firstVisibleItemIndex > 5 } }
    Scaffold(
        topBar = {
            TopBar("Tìm mộ liệt sĩ") {
                if (s.systemRole.canModerate) {
                    // Ghi số việc chờ ngay trong nút để không lẫn với số thông báo
                    TextButton(onClick = openModeration) {
                        Text("🛡 Duyệt" + if (s.pendingWork > 0) " ${s.pendingWork}" else "",
                            color = MaterialTheme.colorScheme.onPrimary, style = MaterialTheme.typography.labelLarge)
                    }
                }
                BadgedBox(badge = { if (s.unread > 0) Badge { Text("${s.unread}") } }) {
                    TextButton(onClick = openNotifications) { Text("🔔", style = MaterialTheme.typography.titleMedium) }
                }
                TextButton(onClick = openProfile) { Text("👤", style = MaterialTheme.typography.titleMedium) }
            }
        },
        // Đăng bài kiểu Facebook: mở thẳng ô viết tự do (form đầy đủ vẫn mở được từ màn hình đó)
        floatingActionButton = {
            Column(horizontalAlignment = androidx.compose.ui.Alignment.End,
                verticalArrangement = Arrangement.spacedBy(12.dp)) {
                // Lướt xuống sâu (quá 5 mục) thì hiện nút quay lên đầu trang, ngay trên nút Đăng bài
                if (showTop) androidx.compose.material3.SmallFloatingActionButton(
                    onClick = { scope.launch { listState.animateScrollToItem(0) } },
                    modifier = Modifier.semantics { contentDescription = "Lên đầu trang" },
                ) { Text("⬆", style = MaterialTheme.typography.titleLarge) }
                ExtendedFloatingActionButton(onClick = createPost) { Text("+ Đăng bài") }
            }
        },
    ) { inner ->
        LazyColumn(Modifier.fillMaxSize().padding(inner), state = listState) {
            item {
                Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                    OutlinedTextField(
                        s.query.text, { vm.onAction(SearchAction.Text(it)) }, Modifier.fillMaxWidth(), singleLine = true,
                        label = { Text("Tên, quê, nơi hy sinh, di vật, lời kể… (gõ không dấu được)") },
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { vm.onAction(SearchAction.Submit) }),
                    )
                    Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        SourceFilter.entries.forEach { f ->
                            FilterChip(s.query.source == f, { vm.onAction(SearchAction.Source(f)) }, label = { Text(f.label) })
                        }
                    }
                    Row(Modifier.horizontalScroll(rememberScrollState())) {
                        Picker("Quê", s.provinces, s.provinces.firstOrNull { it.code == s.query.province }, { it.name }, "Mọi tỉnh") {
                            vm.onAction(SearchAction.ProvinceFilter(it?.code ?: ""))
                        }
                        Picker("Người cung cấp", ProviderRole.entries, s.query.providerRole, { it.label }, "Mọi vai trò") {
                            vm.onAction(SearchAction.RoleFilter(it))
                        }
                    }
                    Text(
                        "${s.countRecords} bản ghi liệt sĩ · ${s.countPosts} bài người dùng",
                        style = MaterialTheme.typography.labelMedium,
                    )
                }
                ScamWarning()
                ErrorText(s.error)
            }
            itemsIndexed(s.items, key = { _, it -> if (it is SearchItem.PostItem) "p${it.post.id}" else "r${(it as SearchItem.RecordItem).record.id}" }) { i, item ->
                if (i >= s.items.size - 5) LaunchedEffect(s.items.size) { vm.onAction(SearchAction.LoadMore) }
                when (item) {
                    is SearchItem.PostItem -> PostCard(item.post, showContact = true) { openPost(item.post.id) }
                    is SearchItem.RecordItem -> RecordCard(item.record, showContact = !s.systemRole.canModerate) {
                        openRecord(item.record.id)
                    }
                }
            }
            item {
                Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                    when {
                        s.loading -> Text("Đang tải…")
                        s.items.isEmpty() -> Text("Không có kết quả phù hợp.")
                        s.nextPage != null -> OutlinedButton(onClick = { vm.onAction(SearchAction.LoadMore) }) { Text("Xem thêm") }
                    }
                }
            }
        }
    }
}

@Composable
fun PostCard(p: Post, showContact: Boolean = false, onClick: () -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp).clickable(onClick = onClick)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text((if (p.externalSource.isNotBlank()) "Từ Facebook" else "Người dùng") + " · ${p.kind.label}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                if (p.reviewStatus != ReviewStatus.APPROVED) LabelBadge(p.reviewStatus.label, Color(0xFF9A6700))
                if (p.status == "resolved") LabelBadge("Đã tìm thấy", Color(0xFF1A7F37))
                if (p.scamFlag) FlagBadge()
            }
            Text(p.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val facts = listOfNotNull(
                p.martyr.name.ifBlank { null }, p.martyr.birthYear?.let { "SN $it" }, p.martyr.hometown.ifBlank { null },
                p.martyr.unit.ifBlank { null }, p.grave.cemetery.ifBlank { null },
            ).joinToString(" · ")
            if (facts.isNotBlank()) Text(facts, style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val role = p.posterRole?.label?.let { " ($it)" } ?: ""
            Text(
                "${p.author.name}$role · ${p.createdAt} · ${p.commentCount} bình luận" +
                    if (p.images.isNotEmpty()) " · ${p.images.size} ảnh" else "",
                style = MaterialTheme.typography.labelSmall,
            )
            if (showContact && !p.isOwner && p.reviewStatus == ReviewStatus.APPROVED) {
                if (p.externalSource.isNotBlank()) {
                    // Bài nhập từ nhóm Facebook: không có người đăng trong app, chỉ mở bài gốc (luật D11)
                    vn.timmolietsi.app.presentation.contact.OriginalLinkButton(p.externalUrl)
                } else {
                    vn.timmolietsi.app.presentation.contact.ContactButton(
                        vn.timmolietsi.app.domain.model.ContactTarget(
                            vn.timmolietsi.app.domain.model.ContactTargetType.POST, p.id, p.title),
                    )
                }
            }
        }
    }
}

@Composable
fun RecordCard(r: MartyrRecord, showContact: Boolean = false, onClick: () -> Unit) {
    Card(
        Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp).clickable(onClick = onClick),
        colors = CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
    ) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(if (r.isOfficial) "Nguồn chính thống" else "Nguồn cộng đồng · ${r.reportingOrg}", style = MaterialTheme.typography.labelMedium,
                    color = MaterialTheme.colorScheme.secondary)
                if (r.verification == "verified") LabelBadge("Đã xác minh", Color(0xFF1A7F37))
            }
            Text("Liệt sĩ ${r.fullName}", style = MaterialTheme.typography.titleMedium)
            val facts = listOfNotNull(
                r.hometown.ifBlank { null }, r.deathDate.ifBlank { null }?.let { "HS $it" }, r.deathPlace.ifBlank { null },
            ).joinToString(" · ")
            if (facts.isNotBlank()) Text(facts, style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            if (r.cemetery.isNotBlank()) Text("An táng: ${r.cemetery}", style = MaterialTheme.typography.bodySmall, maxLines = 2,
                overflow = TextOverflow.Ellipsis)
            Text("Người cung cấp: ${r.providerName} (${r.providerRoleLabel})", style = MaterialTheme.typography.labelSmall)
            if (showContact) {
                // Dữ liệu sưu tầm (luật D11): không có yêu cầu liên hệ; có trang gốc thì mở trang gốc,
                // không có (danh sách mộ Excel) thì xem hướng dẫn bước tiếp theo trong chi tiết
                if (r.sourceUrl.isNotBlank()) vn.timmolietsi.app.presentation.contact.OriginalLinkButton(r.sourceUrl)
                else TextButton(onClick = onClick) { Text("Xem bước tiếp theo") }
            }
        }
    }
}
