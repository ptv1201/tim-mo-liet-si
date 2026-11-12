package vn.timmolietsi.app.presentation.common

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
import androidx.compose.material3.DropdownMenu
import androidx.compose.material3.DropdownMenuItem
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.produceState
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.ImageBitmap
import androidx.compose.ui.graphics.asImageBitmap
import androidx.compose.ui.layout.ContentScale
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.text.style.TextOverflow
import androidx.compose.ui.unit.dp
import android.widget.Toast
import kotlinx.coroutines.flow.Flow

const val DEFAULT_SCAM_WARNING =
    "Cảnh giác lừa đảo: không chuyển tiền, đặt cọc hay trả phí cho bất kỳ ai hứa chỉ mộ. " +
        "Kết quả khớp trên ứng dụng luôn miễn phí và do người kiểm duyệt xác nhận."

/** Bộ tải ảnh do tầng di cung cấp (gọi repository), để UI không phụ thuộc tầng data. */
val LocalImageLoader = staticCompositionLocalOf<suspend (String) -> ByteArray> { { ByteArray(0) } }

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
fun Badge(text: String, color: Color) {
    Text(
        text, color = Color.White, style = MaterialTheme.typography.labelSmall,
        modifier = Modifier.background(color, RoundedCornerShape(4.dp)).padding(horizontal = 6.dp, vertical = 2.dp),
    )
}

@Composable
fun FlagBadge() = Badge("Nghi lừa đảo – cẩn thận", Color(0xFFCF222E))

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

/** Ảnh tải từ máy chủ qua [LocalImageLoader], giải mã bằng BitmapFactory. */
@Composable
fun RemoteImage(url: String, modifier: Modifier = Modifier) {
    val loader = LocalImageLoader.current
    val bmp by produceState<ImageBitmap?>(null, url) {
        value = runCatching {
            val bytes = loader(url)
            BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = 2 })?.asImageBitmap()
        }.getOrNull()
    }
    val b = bmp
    if (b == null) Box(modifier.heightIn(min = 120.dp).background(MaterialTheme.colorScheme.surfaceVariant))
    else Image(b, contentDescription = "Ảnh đính kèm", modifier = modifier, contentScale = ContentScale.Crop)
}

/** Hộp thoại nhập lý do/ghi chú. [required] = bắt buộc nhập mới bấm được. */
@Composable
fun ReasonDialog(
    title: String, hint: String, confirm: String = "Gửi", required: Boolean = true,
    onDismiss: () -> Unit, onSubmit: (String) -> Unit,
) {
    var reason by remember { mutableStateOf("") }
    AlertDialog(
        onDismissRequest = onDismiss,
        title = { Text(title) },
        text = {
            Column {
                Text(hint, style = MaterialTheme.typography.bodySmall)
                OutlinedTextField(reason, { reason = it }, Modifier.fillMaxWidth(), minLines = 2)
            }
        },
        confirmButton = { TextButton(onClick = { onSubmit(reason) }, enabled = !required || reason.isNotBlank()) { Text(confirm) } },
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

/** Menu chọn một giá trị từ danh sách. */
@Composable
fun <T> Picker(label: String, options: List<T>, selected: T?, display: (T) -> String, empty: String? = null, onSelect: (T?) -> Unit) {
    var open by remember { mutableStateOf(false) }
    Box {
        TextButton(onClick = { open = true }) { Text("$label: ${selected?.let(display) ?: (empty ?: "—")} ▾") }
        DropdownMenu(open, { open = false }) {
            if (empty != null) DropdownMenuItem(text = { Text(empty) }, onClick = { onSelect(null); open = false })
            options.forEach { o -> DropdownMenuItem(text = { Text(display(o)) }, onClick = { onSelect(o); open = false }) }
        }
    }
}

/** Hiện các Effect dạng thông báo ngắn. */
@Composable
fun <E> CollectEffects(effects: Flow<E>, handle: (E) -> Unit) {
    LaunchedEffect(effects) { effects.collect { handle(it) } }
}

@Composable
fun rememberToaster(): (String) -> Unit {
    val ctx = LocalContext.current
    return remember(ctx) { { msg: String -> Toast.makeText(ctx, msg, Toast.LENGTH_SHORT).show() } }
}
