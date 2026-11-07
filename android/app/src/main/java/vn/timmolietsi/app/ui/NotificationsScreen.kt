package vn.timmolietsi.app.ui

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
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.AppNotification
import vn.timmolietsi.app.data.Match

@Composable
fun NotificationsScreen(api: Api, back: () -> Unit, openPost: (Long) -> Unit, openMatches: () -> Unit) {
    var items by remember { mutableStateOf<List<AppNotification>?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(Unit) { try { items = api.notifications() } catch (e: Exception) { error = e.message } }

    Scaffold(topBar = {
        TopBar("Thông báo", back) {
            TextButton(onClick = { scope.launch { runCatching { api.markAllRead(); items = api.notifications() } } }) {
                Text("Đọc hết", color = MaterialTheme.colorScheme.onPrimary)
            }
        }
    }) { inner ->
        val list = items
        if (list == null) { if (error != null) ErrorText(error) else Loading(); return@Scaffold }
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                OutlinedButton(onClick = openMatches, modifier = Modifier.fillMaxWidth().padding(12.dp)) { Text("Xem các kết quả khớp của tôi") }
            }
            if (list.isEmpty()) item { Text("Chưa có thông báo.", Modifier.padding(16.dp)) }
            items(list, key = { it.id }) { n ->
                Card(
                    Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 4.dp).clickable {
                        scope.launch { runCatching { api.markRead(n.id) } }
                        when {
                            n.kind == "match" || n.kind == "contact" -> openMatches()
                            n.postId != null -> openPost(n.postId)
                        }
                    },
                    colors = if (n.isRead) CardDefaults.cardColors() else CardDefaults.cardColors(containerColor = MaterialTheme.colorScheme.secondaryContainer),
                ) {
                    Column(Modifier.padding(12.dp)) {
                        Text(n.title, fontWeight = if (n.isRead) FontWeight.Normal else FontWeight.Bold)
                        if (n.body.isNotBlank()) Text(n.body, style = MaterialTheme.typography.bodySmall)
                        Text(n.createdAt, style = MaterialTheme.typography.labelSmall)
                    }
                }
            }
        }
    }
}

@Composable
fun MatchesScreen(api: Api, back: () -> Unit, openPost: (Long) -> Unit) {
    var items by remember { mutableStateOf<List<Match>?>(null) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()
    LaunchedEffect(Unit) { try { items = api.matches() } catch (e: Exception) { error = e.message } }

    Scaffold(topBar = { TopBar("Kết quả khớp", back) }) { inner ->
        val list = items
        if (list == null) { if (error != null) ErrorText(error) else Loading(); return@Scaffold }
        LazyColumn(Modifier.fillMaxSize().padding(inner)) {
            item {
                Text(
                    "Đây là GỢI Ý do người kiểm duyệt xác nhận sơ bộ, CHƯA PHẢI kết quả xác minh chính thức. " +
                        "Hãy đối chiếu giấy tờ và liên hệ cơ quan chức năng (Sở Nội vụ/LĐTBXH) để xác minh.",
                    Modifier.padding(12.dp), style = MaterialTheme.typography.bodySmall,
                )
                ScamWarning()
                ErrorText(error)
            }
            if (list.isEmpty()) item { Text("Chưa có kết quả khớp nào.", Modifier.padding(16.dp)) }
            items(list, key = { it.id }) { m ->
                Card(Modifier.fillMaxWidth().padding(horizontal = 12.dp, vertical = 6.dp)) {
                    Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                        if (m.myPostTitle.isNotBlank()) Text("Bài của bạn: ${m.myPostTitle}", style = MaterialTheme.typography.labelMedium)
                        Text(m.otherTitle.ifBlank { m.otherName }, style = MaterialTheme.typography.titleMedium)
                        Field("Liệt sĩ", m.otherName)
                        Field("Nghĩa trang", m.otherCemetery)
                        Field("Vị trí mộ", m.otherGrave)
                        Field("Nguồn dữ liệu", m.otherSource)
                        if (m.reason.isNotBlank()) Text("Ghi chú: ${m.reason}", style = MaterialTheme.typography.bodySmall)
                        Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                            m.otherPostId?.let { pid -> OutlinedButton(onClick = { openPost(pid) }) { Text("Xem bài") } }
                            when {
                                m.contactShared -> Text("Đã kết nối liên hệ qua người kiểm duyệt.", Modifier.padding(top = 12.dp))
                                m.myConsent -> Text("Bạn đã đồng ý. Đang chờ bên kia.", Modifier.padding(top = 12.dp))
                                else -> Button(onClick = {
                                    scope.launch {
                                        try {
                                            val updated = api.consent(m.id)
                                            items = list.map { if (it.id == m.id) updated else it }
                                        } catch (e: Exception) { error = e.message }
                                    }
                                }) { Text("Đồng ý kết nối") }
                            }
                        }
                    }
                }
            }
        }
    }
}
