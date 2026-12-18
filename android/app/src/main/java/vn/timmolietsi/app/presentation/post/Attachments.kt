package vn.timmolietsi.app.presentation.post

import android.content.Context
import android.net.Uri
import android.provider.OpenableColumns
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.PickVisualMediaRequest
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import vn.timmolietsi.app.domain.model.PendingAttachment
import vn.timmolietsi.app.domain.repository.PostRepository

const val MAX_IMAGES = 10
const val MAX_FILES = 5
private const val MAX_FILE_BYTES = 20 * 1024 * 1024

/** Loại file người đăng được chọn: bảng tính danh sách liệt sĩ, giấy tờ PDF / Word. */
val FILE_MIME_TYPES = arrayOf(
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel", "text/csv",
    "text/comma-separated-values", "application/pdf", "application/msword",
    "application/vnd.openxmlformats-officedocument.wordprocessingml.document", "text/plain",
)

/** Đọc file người dùng chọn (tên hiển thị, loại, nội dung). null nếu không đọc được hoặc quá lớn. */
fun readAttachment(context: Context, uri: Uri, isImage: Boolean): PendingAttachment? {
    val cr = context.contentResolver
    val name = cr.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { c ->
        if (c.moveToFirst()) c.getString(0) else null
    } ?: uri.lastPathSegment ?: if (isImage) "anh.jpg" else "tep"
    val mime = cr.getType(uri) ?: if (isImage) "image/jpeg" else "application/octet-stream"
    val bytes = cr.openInputStream(uri)?.use { it.readBytes() } ?: return null
    if (bytes.size > MAX_FILE_BYTES) return null
    return PendingAttachment(name, mime, bytes, isImage)
}

/** Tải các ảnh / file đã chọn lên bài vừa lưu. Trả về danh sách lỗi (tên file: lý do); bài vẫn được giữ. */
suspend fun uploadAttachments(posts: PostRepository, postId: Long, items: List<PendingAttachment>): List<String> {
    val errors = mutableListOf<String>()
    for (a in items) {
        runCatching {
            if (a.isImage) posts.uploadImage(postId, a.bytes, a.mime) else posts.uploadFile(postId, a.bytes, a.mime, a.name)
        }.onFailure { errors += "${a.name}: ${it.message ?: "lỗi"}" }
    }
    return errors
}

/**
 * Khung "Ảnh và file đính kèm" ngay trong form đăng bài: chọn ảnh (giấy báo tử, bia mộ…) và file danh sách
 * (Excel/CSV) hoặc giấy tờ (PDF/Word). File chỉ tải lên sau khi bấm Gửi bài.
 */
@Composable
fun AttachmentsSection(items: List<PendingAttachment>, onAdd: (List<PendingAttachment>) -> Unit, onRemove: (Int) -> Unit,
                       onTooLarge: (String) -> Unit = {}) {
    val context = LocalContext.current
    val images = items.count { it.isImage }
    val files = items.size - images
    val pickImages = rememberLauncherForActivityResult(ActivityResultContracts.PickMultipleVisualMedia(MAX_IMAGES)) { uris ->
        val read = uris.take(MAX_IMAGES - images).mapNotNull { readAttachment(context, it, true) }
        if (read.size < uris.size) onTooLarge("Một số ảnh vượt giới hạn (tối đa $MAX_IMAGES ảnh, mỗi ảnh 20 MB).")
        onAdd(read)
    }
    val pickFiles = rememberLauncherForActivityResult(ActivityResultContracts.OpenMultipleDocuments()) { uris ->
        val read = uris.take(MAX_FILES - files).mapNotNull { readAttachment(context, it, false) }
        if (read.size < uris.size) onTooLarge("Một số file vượt giới hạn (tối đa $MAX_FILES file, mỗi file 20 MB).")
        onAdd(read)
    }
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            Text("📎 Ảnh và file đính kèm", style = MaterialTheme.typography.titleSmall)
            Text("Ảnh giấy báo tử, bia mộ, Bằng Tổ quốc ghi công… Danh sách liệt sĩ dạng Excel/CSV sẽ được đọc và đưa vào "
                + "tìm kiếm sau khi bài được duyệt. PDF/Word được lưu để người xem tải về.",
                style = MaterialTheme.typography.bodySmall)
            Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                OutlinedButton(enabled = images < MAX_IMAGES, modifier = Modifier.weight(1f).heightIn(min = 52.dp),
                    onClick = { pickImages.launch(PickVisualMediaRequest(ActivityResultContracts.PickVisualMedia.ImageOnly)) }) {
                    Text("🖼 Thêm ảnh")
                }
                OutlinedButton(enabled = files < MAX_FILES, modifier = Modifier.weight(1f).heightIn(min = 52.dp),
                    onClick = { pickFiles.launch(FILE_MIME_TYPES) }) {
                    Text("📄 Thêm file")
                }
            }
            items.forEachIndexed { i, a ->
                Row(verticalAlignment = Alignment.CenterVertically) {
                    Text((if (a.isImage) "🖼 " else "📄 ") + a.name, Modifier.weight(1f), maxLines = 1,
                        overflow = TextOverflow.Ellipsis, style = MaterialTheme.typography.bodyMedium)
                    Text(a.sizeLabel, style = MaterialTheme.typography.labelSmall)
                    TextButton(onClick = { onRemove(i) }) { Text("✕ Bỏ", color = MaterialTheme.colorScheme.error) }
                }
            }
            if (items.isNotEmpty()) Text("$images ảnh, $files file sẽ được tải lên khi bấm Gửi bài.",
                style = MaterialTheme.typography.labelSmall)
        }
    }
}
