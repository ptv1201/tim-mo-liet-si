package vn.timmolietsi.app.ui

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.HorizontalDivider
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import org.json.JSONObject
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.Comment
import vn.timmolietsi.app.data.Post

@Composable
fun PostDetailScreen(api: Api, id: Long, back: () -> Unit, edit: () -> Unit) {
    var post by remember { mutableStateOf<Post?>(null) }
    var comments by remember { mutableStateOf<List<Comment>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    var info by remember { mutableStateOf<String?>(null) }
    var newComment by remember { mutableStateOf("") }
    var replyTo by remember { mutableStateOf<Comment?>(null) }
    var reportPost by remember { mutableStateOf(false) }
    var reportComment by remember { mutableStateOf<Comment?>(null) }
    var confirmBlock by remember { mutableStateOf<Pair<Long, String>?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    var reload by remember { mutableIntStateOf(0) }
    val scope = rememberCoroutineScope()
    val context = LocalContext.current

    LaunchedEffect(id, reload) {
        try {
            post = api.post(id)
            comments = api.comments(id)
        } catch (e: Exception) {
            error = e.message
        }
    }

    fun act(block: suspend () -> Unit) {
        scope.launch {
            error = null
            try { block() } catch (e: Exception) { error = e.message }
        }
    }

    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) act {
            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
            val bytes = context.contentResolver.openInputStream(uri)?.use { it.readBytes() } ?: return@act
            if (bytes.size > 8_000_000) { error = "Ảnh quá lớn (tối đa 8MB)."; return@act }
            info = "Đang tải ảnh…"
            api.uploadImage(id, bytes, mime, "anh." + mime.substringAfter("/"))
            info = "Đã tải ảnh lên."
            reload++
        }
    }

    Scaffold(
        topBar = {
            TopBar("Chi tiết bài", back) {
                val p = post
                if (p != null && p.isOwner) TextButton(onClick = edit) { Text("Sửa", color = MaterialTheme.colorScheme.onPrimary) }
            }
        },
        bottomBar = {
            Surface(tonalElevation = 3.dp) {
                Column(Modifier.fillMaxWidth().imePadding().padding(8.dp)) {
                    replyTo?.let {
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Trả lời ${it.author.name}", style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
                            TextButton(onClick = { replyTo = null }) { Text("Bỏ") }
                        }
                    }
                    Row(verticalAlignment = Alignment.CenterVertically) {
                        OutlinedTextField(
                            newComment, { newComment = it }, Modifier.weight(1f),
                            placeholder = { Text("Viết bình luận / bổ sung thông tin…") }, maxLines = 4,
                        )
                        TextButton(
                            enabled = newComment.isNotBlank(),
                            onClick = {
                                act {
                                    api.addComment(id, newComment.trim(), replyTo?.id)
                                    newComment = ""
                                    replyTo = null
                                    comments = api.comments(id)
                                }
                            },
                        ) { Text("Gửi") }
                    }
                }
            }
        },
    ) { inner ->
        val p = post
        if (p == null) {
            if (error != null) ErrorText(error) else Loading()
            return@Scaffold
        }
        LazyColumn(Modifier.fillMaxSize().padding(inner).padding(horizontal = 16.dp)) {
            item {
                Column(Modifier.padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("${p.kindLabel} · ${p.statusLabel}", style = MaterialTheme.typography.labelMedium, color = MaterialTheme.colorScheme.primary)
                        if (p.scamFlag) FlagBadge()
                    }
                    Text(p.title, style = MaterialTheme.typography.headlineSmall)
                    Text("${p.author.name} · ${p.createdAt}", style = MaterialTheme.typography.labelSmall)
                    if (p.body.isNotBlank()) Text(p.body, Modifier.padding(vertical = 8.dp))
                }
                SectionTitle("Thông tin liệt sĩ")
                Field("Họ tên", p.martyrName)
                Field("Tên gọi khác", p.aliases)
                Field("Năm sinh", p.birthYear?.toString())
                Field("Quê quán", p.hometown)
                Field("Cha", p.fatherName)
                Field("Mẹ", p.motherName)
                Field("Đơn vị", p.unit)
                Field("Năm nhập ngũ", p.enlistYear?.toString())
                Field("Năm hy sinh", p.deathYear?.toString())
                Field("Nơi hy sinh", p.deathPlace)
                Field("Nơi an táng đã biết", p.knownBurial)
                if (!p.isSeeking) {
                    SectionTitle("Thông tin phần mộ")
                    Field("Nghĩa trang", p.cemetery)
                    Field("Vị trí mộ", p.graveLocation)
                    Field("Thông tin trên bia", p.inscription)
                }
                p.images.forEach { url ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
                        RemoteImage(api, url, Modifier.fillMaxWidth().height(220.dp))
                    }
                }
                ScamWarning()
                ErrorText(error)
                info?.let { Text(it, style = MaterialTheme.typography.bodySmall) }
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp), modifier = Modifier.padding(vertical = 4.dp)) {
                    if (p.isOwner) {
                        OutlinedButton(onClick = {
                            picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly))
                        }) { Text("Thêm ảnh") }
                        if (p.status == "active") {
                            OutlinedButton(onClick = {
                                act { post = api.updatePost(id, JSONObject().put("status", "resolved")); info = "Đã đánh dấu đã tìm thấy." }
                            }) { Text("Đã tìm thấy") }
                        }
                        TextButton(onClick = { confirmDelete = true }) { Text("Xóa bài", color = MaterialTheme.colorScheme.error) }
                    } else {
                        OutlinedButton(onClick = { reportPost = true }) { Text("Báo cáo") }
                        TextButton(onClick = { confirmBlock = p.author.id to p.author.name }) { Text("Chặn người đăng") }
                    }
                }
                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                SectionTitle("Bình luận (${comments.size})")
            }
            items(comments, key = { it.id }) { c ->
                Column(Modifier.fillMaxWidth().padding(start = if (c.parent != null) 24.dp else 0.dp, top = 6.dp, bottom = 6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(c.author.name, style = MaterialTheme.typography.labelLarge)
                        Text(c.createdAt, style = MaterialTheme.typography.labelSmall)
                        if (c.scamFlag) FlagBadge()
                    }
                    Text(c.body)
                    Row {
                        TextButton(onClick = { replyTo = c }) { Text("Trả lời") }
                        TextButton(onClick = { reportComment = c }) { Text("Báo cáo") }
                    }
                }
            }
            item { Text(" ", Modifier.height(24.dp)) }
        }
    }

    if (reportPost) ReasonDialog("Báo cáo bài viết", { reportPost = false }) { r ->
        reportPost = false
        act { api.reportPost(id, r); info = "Đã gửi báo cáo. Cảm ơn bạn." }
    }
    reportComment?.let { c ->
        ReasonDialog("Báo cáo bình luận", { reportComment = null }) { r ->
            reportComment = null
            act { api.reportComment(c.id, r); info = "Đã gửi báo cáo. Cảm ơn bạn." }
        }
    }
    confirmBlock?.let { (uid, name) ->
        ConfirmDialog("Chặn $name?", "Bạn sẽ không thấy bài và bình luận của người này nữa.", "Chặn", { confirmBlock = null }) {
            confirmBlock = null
            act { api.blockUser(uid); back() }
        }
    }
    if (confirmDelete) ConfirmDialog("Xóa bài?", "Bài và toàn bộ bình luận sẽ bị xóa vĩnh viễn.", "Xóa", { confirmDelete = false }) {
        confirmDelete = false
        act { api.deletePost(id); back() }
    }
}
