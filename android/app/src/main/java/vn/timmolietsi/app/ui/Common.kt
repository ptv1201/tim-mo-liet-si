package vn.timmolietsi.app.ui

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.RowScope
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.heightIn
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.statusBarsPadding
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import vn.timmolietsi.app.data.Api

const val DEFAULT_SCAM_WARNING =
    "Cảnh giác lừa đảo: không chuyển tiền, đặt cọc hay trả phí cho bất kỳ ai hứa chỉ mộ. " +
        "Kết quả khớp trên ứng dụng luôn miễn phí và do người kiểm duyệt xác nhận."

@Composable
fun TopBar(title: String, back: (() -> Unit)? = null, actions: @Composable RowScope.() -> Unit = {}) {
    Surface(color = MaterialTheme.colorScheme.primary, contentColor = MaterialTheme.colorScheme.onPrimary) {
        Row(
            Modifier.fillMaxWidth().statusBarsPadding().padding(horizontal = 4.dp, vertical = 4.dp),
            verticalAlignment = Alignment.CenterVertically,
        ) {
            if (back != null) {
                TextButton(onClick = back) { Text("‹ Quay lại", color = MaterialTheme.colorScheme.onPrimary) }
            }
            Text(
                title, Modifier.weight(1f).padding(horizontal = 12.dp), style = MaterialTheme.typography.titleLarge,
                maxLines = 1, overflow = TextOverflow.Ellipsis,
            )
            actions()
        }
    }
}

@Composable
fun ScamWarning(text: String = DEFAULT_SCAM_WARNING) {
    Box(
        Modifier.fillMaxWidth().padding(12.dp)
            .background(Color(0xFFFFF4E5), RoundedCornerShape(8.dp)).padding(10.dp),
    ) { Text("⚠ $text", color = Color(0xFF7A4100), style = MaterialTheme.typography.bodySmall) }
}

@Composable
fun FlagBadge() {
    Text(
        "Nghi lừa đảo – cẩn thận", color = Color.White, style = MaterialTheme.typography.labelSmall,
        modifier = Modifier.background(Color(0xFFCF222E), RoundedCornerShape(4.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
    )
}

@Composable
fun Loading() = Box(Modifier.fillMaxSize(), contentAlignment = Alignment.Center) { CircularProgressIndicator() }

@Composable
fun ErrorText(msg: String?) {
    if (!msg.isNullOrBlank()) Text(msg, color = MaterialTheme.colorScheme.error, modifier = Modifier.padding(8.dp))
}

@Composable
fun Field(label: String, value: String?) {
    if (value.isNullOrBlank()) return
    Row(Modifier.padding(vertical = 2.dp), horizontalArrangement = Arrangement.spacedBy(6.dp)) {
        Text("$label:", fontWeight = FontWeight.SemiBold, style = MaterialTheme.typography.bodyMedium)
        Text(value, style = MaterialTheme.typography.bodyMedium)
    }
}

@Composable
fun SectionTitle(text: String) =
    Text(text, style = MaterialTheme.typography.titleMedium, modifier = Modifier.padding(top = 16.dp, bottom = 4.dp))

/** Ảnh tải từ máy chủ bằng BitmapFactory (không cần thư viện ngoài). */
@Composable
fun RemoteImage(api: Api, url: String, modifier: Modifier = Modifier) {
    val bmp by produceState<ImageBitmap?>(null, url) {
        value = runCatching {
            val bytes = api.imageBytes(url)
            val opts = BitmapFactory.Options().apply { inSampleSize = 2 }
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, opts)?.asImageBitmap()
        }.getOrNull()
    }
    val b = bmp
    if (b == null) {
        Box(modifier.heightIn(min = 120.dp).background(MaterialTheme.colorScheme.surfaceVariant))
    } else {
        Image(b, contentDescription = "Ảnh đính kèm", modifier = modifier, contentScale = ContentScale.Crop)
    }
}

/** Hộp thoại nhập lý do (báo cáo vi phạm). */
@Composable
fun ReasonDialog(title: String, onDismiss: () -> Unit, onSubmit: (String) -> Unit) {
    var reason by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            Column {
                Text("Ví dụ: đòi tiền, thông tin sai, xúc phạm…", style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(reason, { reason = it }, Modifier.fillMaxWidth(), minLines = 2)
            }
        },
        confirmButton = { TextButton(onClick = { onSubmit(reason) }, enabled = reason.isNotBlank()) { Text("Gửi") } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Hủy") } },
    )
}

@Composable
fun ConfirmDialog(title: String, text: String, confirm: String, onDismiss: () -> Unit, onConfirm: () -> Unit) {
    AlertDialog(
        onDismissRequest = onDismiss, title = { Text(title) }, text = { Text(text) },
        confirmButton = { TextButton(onClick = onConfirm) { Text(confirm) } },
        dismissButton = { TextButton(onClick = onDismiss) { Text("Hủy") } },
    )
}
