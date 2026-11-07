package vn.timmolietsi.app.ui

import androidx.compose.foundation.clickable
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.text.KeyboardActions
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.material3.Badge
import androidx.compose.material3.BadgedBox
import androidx.compose.material3.Card
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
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
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.ImeAction
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.ApiException
import vn.timmolietsi.app.data.Post
import vn.timmolietsi.app.data.Province

@Composable
fun FeedScreen(
    api: Api,
    openPost: (Long) -> Unit,
    createPost: () -> Unit,
    openNotifications: () -> Unit,
    openProfile: () -> Unit,
    onAuthError: () -> Unit,
) {
    var query by rememberSaveable { mutableStateOf("") }
    var kind by rememberSaveable { mutableStateOf("") }
    var province by rememberSaveable { mutableStateOf("") }
    var provinces by remember { mutableStateOf<List<Province>>(emptyList()) }
    var posts by remember { mutableStateOf<List<Post>>(emptyList()) }
    var page by remember { mutableIntStateOf(1) }
    var hasNext by remember { mutableStateOf(false) }
    var warning by remember { mutableStateOf(DEFAULT_SCAM_WARNING) }
    var loading by remember { mutableStateOf(true) }
    var error by remember { mutableStateOf<String?>(null) }
    var unread by remember { mutableIntStateOf(0) }
    var reloadKey by remember { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()

    suspend fun load(reset: Boolean) {
        loading = true
        error = null
        try {
            val p = if (reset) 1 else page + 1
            val res = api.posts(query, kind, province, page = p)
            posts = if (reset) res.items else posts + res.items
            page = p
            hasNext = res.hasNext
            if (res.warning.isNotBlank()) warning = res.warning
        } catch (e: ApiException) {
            if (e.code == 401) onAuthError() else error = e.message
        } finally {
            loading = false
        }
    }

    LaunchedEffect(Unit) {
        runCatching { provinces = api.provinces() }
        runCatching { unread = api.unreadCount() }
    }
    LaunchedEffect(kind, province, reloadKey) { load(reset = true) }

    Scaffold(
        topBar = {
            TopBar("Tìm mộ liệt sĩ") {
                BadgedBox(badge = { if (unread > 0) Badge { Text("$unread") } }) {
                    TextButton(onClick = openNotifications) { Text("🔔", style = MaterialTheme.typography.titleMedium) }
                }
                TextButton(onClick = openProfile) { Text("👤", style = MaterialTheme.typography.titleMedium) }
            }
        },
        floatingActionButton = {
            ExtendedFloatingActionButton(onClick = createPost) { Text("+ Đăng bài") }
        },
    ) { inner ->
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Column(Modifier.padding(horizontal = 12.dp, vertical = 8.dp)) {
                    OutlinedTextField(
                        query, { query = it }, Modifier.fillMaxWidth(), singleLine = true,
                        label = { Text("Tìm theo tên, quê, đơn vị… (gõ không dấu cũng được)") },
                        keyboardOptions = KeyboardOptions(imeAction = ImeAction.Search),
                        keyboardActions = KeyboardActions(onSearch = { reloadKey++ }),
                    )
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        FilterChip(kind == "", { kind = "" }, label = { Text("Tất cả") })
                        FilterChip(kind == "seeking", { kind = "seeking" }, label = { Text("Tìm mộ") })
                        FilterChip(kind == "providing", { kind = "providing" }, label = { Text("Cung cấp") })
                    }
                    ProvincePicker(provinces, province) { province = it }
                }
                ScamWarning(warning)
                ErrorText(error)
            }
            items(posts, key = { it.id }) { PostCard(it) { openPost(it.id) } }
            item {
                Box(Modifier.fillMaxWidth().padding(16.dp), contentAlignment = Alignment.Center) {
                    when {
                        loading -> Text("Đang tải…")
                        posts.isEmpty() -> Text("Chưa có bài phù hợp.")
                        hasNext -> OutlinedButton(onClick = { scope.launch { load(reset = false) } }) { Text("Xem thêm") }
                    }
                }
            }
        }
    }
}

@Composable
private fun ProvincePicker(provinces: List<Province>, selected: String, onSelect: (String) -> Unit) {
    var open by remember { mutableStateOf(false) }
    val label = provinces.firstOrNull { it.code == selected }?.name ?: "Mọi tỉnh/thành"
    Box {
        TextButton(onClick = { open = true }) { Text("Quê quán: $label ▾") }
        DropdownMenu(open, { open = false }) {
            DropdownMenuItem(text = { Text("Mọi tỉnh/thành") }, onClick = { onSelect(""); open = false })
            provinces.forEach { p ->
                DropdownMenuItem(text = { Text(p.name) }, onClick = { onSelect(p.code); open = false })
            }
        }
    }
}

@Composable
fun PostCard(p: Post, onClick: () -> Unit) {
    Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp).clickable(onClick = onClick)) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text(p.kindLabel, style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                if (p.status == "resolved") Text("· Đã tìm thấy", style = MaterialTheme.typography.labelMedium)
                if (p.scamFlag) FlagBadge()
            }
            Text(p.title, style = MaterialTheme.typography.titleMedium, maxLines = 2, overflow = TextOverflow.Ellipsis)
            val facts = listOfNotNull(
                p.martyrName.ifBlank { null },
                p.birthYear?.let { "SN $it" },
                p.hometown.ifBlank { null },
                p.unit.ifBlank { null },
                p.cemetery.ifBlank { null },
            ).joinToString(" · ")
            if (facts.isNotBlank()) Text(facts, style = MaterialTheme.typography.bodySmall, maxLines = 2, overflow = TextOverflow.Ellipsis)
            Text(
                "${p.author.name} · ${p.createdAt} · ${p.commentCount} bình luận" + if (p.images.isNotEmpty()) " · ${p.images.size} ảnh" else "",
                style = MaterialTheme.typography.labelSmall,
            )
        }
    }
}
