package vn.timmolietsi.app.presentation.post

import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.background
import androidx.compose.foundation.horizontalScroll
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.shape.RoundedCornerShape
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
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ConfirmDialog
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Field
import vn.timmolietsi.app.presentation.common.FlagBadge
import vn.timmolietsi.app.presentation.common.ImageViewer
import vn.timmolietsi.app.presentation.common.Loading
import vn.timmolietsi.app.presentation.common.ReasonDialog
import vn.timmolietsi.app.presentation.common.RemoteImage
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.SectionTitle
import vn.timmolietsi.app.presentation.common.TopBar
import vn.timmolietsi.app.presentation.common.appViewModel
import vn.timmolietsi.app.presentation.common.rememberToaster

@Composable
fun PostDetailScreen(id: Long, back: () -> Unit, edit: () -> Unit) {
    val vm = appViewModel(key = "post-$id") { PostDetailViewModel(it.postRepository, it.moderationRepository, it.currentUser) }
    val s by vm.state.collectAsStateWithLifecycle()
    val toast = rememberToaster()
    val context = LocalContext.current
    var reportPost by remember { mutableStateOf(false) }
    var reportComment by remember { mutableStateOf<Comment?>(null) }
    var confirmBlock by remember { mutableStateOf(false) }
    var confirmDelete by remember { mutableStateOf(false) }
    var modDelete by remember { mutableStateOf(false) }
    var viewing by remember { mutableStateOf<Int?>(null) }
    val filePicker = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        val items = uris.take(MAX_FILES).mapNotNull { readAttachment(context, it, false) }
        if (items.isNotEmpty()) vm.onAction(PostDetailAction.UploadFiles(items))
    }

    LaunchedEffect(id) { vm.onAction(PostDetailAction.Load(id)) }
    viewing?.let { start -> s.post?.let { ImageViewer(it.images, start) { viewing = null } } }
    CollectEffects(vm.effects) {
        when (it) {
            is PostDetailEffect.Toast -> toast(it.msg)
            PostDetailEffect.Close -> back()
        }
    }
    val picker = rememberLauncherForActivityResult(ActivityResultContracts.PickVisualMedia()) { uri ->
        if (uri != null) {
            val mime = context.contentResolver.getType(uri) ?: "image/jpeg"
            context.contentResolver.openInputStream(uri)?.use { it.readBytes() }?.let {
                vm.onAction(PostDetailAction.UploadImage(it, mime))
            }
        }
    }

    Scaffold(
        topBar = {
            TopBar("Chi tiết bài", back) {
                if (s.post?.isOwner == true) TextButton(onClick = edit) { Text("Sửa", color = MaterialTheme.colorScheme.onPrimary) }
            }
        },
        bottomBar = { CommentBar(s, vm::onAction) },
    ) { inner ->
        val p = s.post
        if (p == null) { if (s.error != null) ErrorText(s.error) else Loading(); return@Scaffold }
        LazyColumn(Modifier.fillMaxSize().padding(inner).padding(horizontal = 16.dp)) {
            item {
                if (p.reviewStatus != ReviewStatus.APPROVED) {
                    val msg = if (p.reviewStatus == ReviewStatus.PENDING)
                        "Bài đang chờ kiểm duyệt: chỉ bạn thấy bài này cho đến khi được duyệt."
                    else if (p.isOwner) "Bài bị trả về để sửa. Lý do: ${p.reviewNote}\nBấm \"Sửa\" ở góc trên, sửa xong bài " +
                        "tự quay lại hàng chờ duyệt. Không muốn sửa thì bấm \"Xóa bài\"."
                    else "Bài đã trả về cho người đăng sửa. Lý do: ${p.reviewNote}"
                    Text(msg, color = Color(0xFF7A4100), style = MaterialTheme.typography.bodySmall,
                        modifier = Modifier.padding(top = 12.dp).fillMaxWidth()
                            .background(Color(0xFFFFF4E5), RoundedCornerShape(8.dp)).padding(10.dp))
                }
                Column(Modifier.padding(top = 12.dp), verticalArrangement = Arrangement.spacedBy(4.dp)) {
                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp), verticalAlignment = Alignment.CenterVertically) {
                        Text("${p.kind.label} · ${p.statusLabel}", style = MaterialTheme.typography.labelMedium,
                            color = MaterialTheme.colorScheme.primary)
                        if (p.scamFlag) FlagBadge()
                    }
                    Text(p.title, style = MaterialTheme.typography.headlineSmall)
                    Text("${p.author.name}${p.posterRole?.let { " · ${it.label}" } ?: ""} · ${p.createdAt}",
                        style = MaterialTheme.typography.labelSmall)
                    if (p.externalSource.isNotBlank()) {
                        val uri = androidx.compose.ui.platform.LocalUriHandler.current
                        Row(verticalAlignment = Alignment.CenterVertically) {
                            Text("Nguồn: ${p.externalSource}", style = MaterialTheme.typography.labelSmall,
                                modifier = Modifier.weight(1f))
                            if (p.externalUrl.isNotBlank()) TextButton(onClick = { uri.openUri(p.externalUrl) }) { Text("Bài gốc") }
                        }
                    }
                    if (p.body.isNotBlank()) Text(p.body, Modifier.padding(vertical = 8.dp))
                }
                val m = p.martyr
                SectionTitle("Thông tin liệt sĩ")
                Field("Họ tên", m.name); Field("Tên gọi khác", m.aliases); Field("Năm sinh", m.birthYear?.toString())
                Field("Quê quán", m.hometown); Field("Cha", m.fatherName); Field("Mẹ", m.motherName)
                Field("Đơn vị", m.unit); Field("Cấp bậc", m.rank); Field("Chức vụ", m.position)
                Field("Nhập ngũ", m.enlistDate.ifBlank { m.enlistYear?.toString() ?: "" })
                Field("Hy sinh", m.deathDate.ifBlank { m.deathYear?.toString() ?: "" })
                Field("Lý do hy sinh", m.deathReason); Field("Nơi hy sinh", m.deathPlace)
                Field("Nơi an táng đã biết", m.knownBurial)
                if (p.kind == PostKind.PROVIDING) {
                    SectionTitle("Thông tin phần mộ")
                    Field("Nghĩa trang", p.grave.cemetery); Field("Vị trí mộ", p.grave.location)
                    Field("Thông tin trên bia", p.grave.inscription)
                }
                if (p.relics.isNotBlank() || p.burialStory.isNotBlank()) {
                    SectionTitle("Di vật & lời kể")
                    Field("Di vật", p.relics)
                    Field("Lời kể vị trí chôn cất", p.burialStory)
                }
                if (p.images.isNotEmpty()) {
                    SectionTitle("Ảnh (${p.images.size}) – chạm vào ảnh để xem nguyên ảnh, phóng to")
                }
                p.images.forEachIndexed { i, url ->
                    Card(Modifier.fillMaxWidth().padding(vertical = 6.dp)) {
                        // Hiện trọn ảnh (không cắt), cao tối đa 420dp; chạm để xem toàn màn hình
                        RemoteImage(url, Modifier.fillMaxWidth().heightIn(max = 420.dp), onClick = { viewing = i })
                    }
                }
                if (p.files.isNotEmpty() || p.isOwner) {
                    SectionTitle("File đính kèm (${p.files.size})")
                    p.files.forEach { f -> AttachmentRow(f, canRemove = p.isOwner) { vm.onAction(PostDetailAction.RemoveFile(f.id)) } }
                    if (p.isOwner && p.files.size < MAX_FILES) OutlinedButton(onClick = { filePicker.launch(FILE_MIME_TYPES) }) {
                        Text("📄 Thêm file (Excel, CSV, PDF, Word)")
                    }
                }
                ScamWarning()
                Row(Modifier.horizontalScroll(rememberScrollState()), horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    if (p.isOwner) {
                        OutlinedButton(onClick = { picker.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }) {
                            Text("Thêm ảnh")
                        }
                        if (p.status == "active") OutlinedButton(onClick = { vm.onAction(PostDetailAction.MarkResolved) }) { Text("Đã tìm thấy") }
                        TextButton(onClick = { confirmDelete = true }) { Text("Xóa bài", color = MaterialTheme.colorScheme.error) }
                    } else {
                        if (p.externalSource.isNotBlank()) {
                            // Bài nhập từ nhóm Facebook: liên hệ người đăng ngay trên bài gốc (luật D11)
                            vn.timmolietsi.app.presentation.contact.OriginalLinkButton(p.externalUrl, filled = true)
                        } else if (p.reviewStatus == ReviewStatus.APPROVED) {
                            vn.timmolietsi.app.presentation.contact.ContactButton(
                                vn.timmolietsi.app.domain.model.ContactTarget(
                                    vn.timmolietsi.app.domain.model.ContactTargetType.POST, p.id, p.title),
                            )
                        }
                        OutlinedButton(onClick = { reportPost = true }) { Text("Báo cáo") }
                        TextButton(onClick = { confirmBlock = true }) { Text("Chặn người đăng") }
                    }
                }
                if (s.canModDelete) {
                    // Dòng riêng, không nằm trong hàng cuộn ngang để luôn thấy đủ nút
                    OutlinedButton(onClick = { modDelete = true }, modifier = Modifier.fillMaxWidth().padding(top = 8.dp)) {
                        Text("🗑 Xóa bài (quyền ${if (s.role.canAdminister) "quản trị viên" else "kiểm duyệt viên"})",
                            color = MaterialTheme.colorScheme.error)
                    }
                }
                HorizontalDivider(Modifier.padding(vertical = 8.dp))
                SectionTitle("Bình luận (${s.comments.size})")
                Text("Hỏi đáp, bổ sung thông tin: người có kinh nghiệm có thể trả lời tại đây.",
                    style = MaterialTheme.typography.bodySmall)
            }
            items(s.comments, key = { it.id }) { c ->
                Column(Modifier.fillMaxWidth().padding(start = if (c.parentId != null) 24.dp else 0.dp, top = 6.dp, bottom = 6.dp)) {
                    Row(verticalAlignment = Alignment.CenterVertically, horizontalArrangement = Arrangement.spacedBy(6.dp)) {
                        Text(c.author.name, style = MaterialTheme.typography.labelLarge)
                        c.author.role?.let { Text(it.label, style = MaterialTheme.typography.labelSmall) }
                        Text(c.createdAt, style = MaterialTheme.typography.labelSmall)
                        if (c.scamFlag) FlagBadge()
                    }
                    Text(c.body)
                    Row {
                        TextButton(onClick = { vm.onAction(PostDetailAction.ReplyTo(c)) }) { Text("Trả lời") }
                        TextButton(onClick = { reportComment = c }) { Text("Báo cáo") }
                    }
                }
            }
            item { Spacer(Modifier.height(24.dp)) }
        }
        if (reportPost) ReasonDialog("Báo cáo bài viết", "Ví dụ: đòi tiền, thông tin sai, xúc phạm…", onDismiss = { reportPost = false }) {
            reportPost = false; vm.onAction(PostDetailAction.ReportPost(it))
        }
        reportComment?.let { c ->
            ReasonDialog("Báo cáo bình luận", "Ví dụ: đòi tiền, thông tin sai, xúc phạm…", onDismiss = { reportComment = null }) {
                reportComment = null; vm.onAction(PostDetailAction.ReportComment(c.id, it))
            }
        }
        if (confirmBlock) ConfirmDialog("Chặn ${p.author.name}?", "Bạn sẽ không thấy bài và bình luận của người này nữa.", "Chặn",
            { confirmBlock = false }) { confirmBlock = false; vm.onAction(PostDetailAction.BlockAuthor(p.author.id)) }
        if (modDelete) ReasonDialog("Xóa hẳn bài “${p.title.take(50)}”?",
            "Không khôi phục được; bài, ảnh, bình luận và các cặp khớp của bài bị xóa. Người đăng nhận lý do.",
            confirm = "Xóa bài", onDismiss = { modDelete = false }) { note ->
            modDelete = false
            vm.onAction(PostDetailAction.ModDelete(note))
        }
        if (confirmDelete) ConfirmDialog("Xóa bài?", "Bài và toàn bộ bình luận sẽ bị xóa vĩnh viễn.", "Xóa",
            { confirmDelete = false }) { confirmDelete = false; vm.onAction(PostDetailAction.Delete) }
    }
}

@Composable
private fun CommentBar(s: PostDetailState, onAction: (PostDetailAction) -> Unit) {
    Surface(tonalElevation = 3.dp) {
        Column(Modifier.fillMaxWidth().imePadding().padding(8.dp)) {
            s.replyTo?.let {
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text("Trả lời ${it.author.name}", style = MaterialTheme.typography.labelMedium, modifier = Modifier.weight(1f))
                    TextButton(onClick = { onAction(PostDetailAction.ReplyTo(null)) }) { Text("Bỏ") }
                }
            }
            Row(verticalAlignment = Alignment.CenterVertically) {
                OutlinedTextField(
                    s.draftComment, { onAction(PostDetailAction.CommentText(it)) }, Modifier.weight(1f),
                    placeholder = { Text("Hỏi, trả lời hoặc bổ sung thông tin…") }, maxLines = 4,
                )
                TextButton(enabled = s.draftComment.isNotBlank() && !s.sending, onClick = { onAction(PostDetailAction.SendComment) }) {
                    Text("Gửi")
                }
            }
        }
    }
}

/** Một file đính kèm: tên, trạng thái nạp dữ liệu, nút mở / tải về. */
@Composable
private fun AttachmentRow(f: vn.timmolietsi.app.domain.model.PostAttachment, canRemove: Boolean, onRemove: () -> Unit) {
    val uri = androidx.compose.ui.platform.LocalUriHandler.current
    val color = when (f.status) {
        "imported" -> Color(0xFF1A7F37); "error" -> MaterialTheme.colorScheme.error; else -> Color(0xFF6E7781)
    }
    androidx.compose.material3.Card(Modifier.fillMaxWidth().padding(vertical = 4.dp)) {
        Column(Modifier.padding(10.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            Text("📄 ${f.name}", style = MaterialTheme.typography.bodyMedium,
                fontWeight = androidx.compose.ui.text.font.FontWeight.SemiBold)
            Text(f.statusLabel + if (f.importedRecords > 0) " · ${"%,d".format(f.importedRecords)} liệt sĩ" else "",
                color = color, style = MaterialTheme.typography.labelMedium)
            if (f.note.isNotBlank()) Text(f.note, style = MaterialTheme.typography.bodySmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                if (f.fileUrl.isNotBlank()) TextButton(onClick = { uri.openUri(f.fileUrl) }) { Text("Mở / tải về") }
                if (f.sourceUrl.isNotBlank()) TextButton(onClick = { uri.openUri(f.sourceUrl) }) { Text("Link gốc") }
                if (canRemove) TextButton(onClick = onRemove) { Text("Gỡ", color = MaterialTheme.colorScheme.error) }
            }
        }
    }
}
