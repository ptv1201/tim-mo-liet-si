package vn.timmolietsi.app.presentation.common

import android.graphics.BitmapFactory
import androidx.compose.foundation.Image
import androidx.compose.foundation.background
import androidx.compose.foundation.clickable
import androidx.compose.foundation.gestures.awaitEachGesture
import androidx.compose.foundation.gestures.awaitFirstDown
import androidx.compose.foundation.gestures.calculatePan
import androidx.compose.foundation.gestures.calculateZoom
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.navigationBarsPadding
import androidx.compose.foundation.pager.HorizontalPager
import androidx.compose.foundation.pager.rememberPagerState
import androidx.compose.runtime.mutableFloatStateOf
import androidx.compose.ui.draw.clipToBounds
import androidx.compose.ui.geometry.Offset
import androidx.compose.ui.graphics.graphicsLayer
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.input.pointer.positionChanged
import androidx.compose.ui.window.Dialog
import androidx.compose.ui.window.DialogProperties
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

/** Giải mã ảnh, thu nhỏ sao cho cạnh dài không quá [maxSide] px (tránh hết bộ nhớ với ảnh chụp 4000px). */
private fun decodeScaled(bytes: ByteArray, maxSide: Int): ImageBitmap? {
    val bounds = BitmapFactory.Options().apply { inJustDecodeBounds = true }
    BitmapFactory.decodeByteArray(bytes, 0, bytes.size, bounds)
    var sample = 1
    while (maxOf(bounds.outWidth, bounds.outHeight) / (sample * 2) >= maxSide) sample *= 2
    return BitmapFactory.decodeByteArray(bytes, 0, bytes.size, BitmapFactory.Options().apply { inSampleSize = sample })
        ?.asImageBitmap()
}

/**
 * Ảnh tải từ máy chủ qua [LocalImageLoader]. Mặc định hiện TRỌN ảnh (Fit), không cắt cho vừa khung,
 * vì ảnh giấy báo tử / bia mộ bị cắt là mất chữ. [onClick] để mở xem toàn màn hình.
 */
@Composable
fun RemoteImage(
    url: String, modifier: Modifier = Modifier, contentScale: ContentScale = ContentScale.Fit,
    maxSide: Int = 1280, onClick: (() -> Unit)? = null,
) {
    val loader = LocalImageLoader.current
    val bmp by produceState<ImageBitmap?>(null, url, maxSide) {
        value = runCatching { decodeScaled(loader(url), maxSide) }.getOrNull()
    }
    val b = bmp
    val m = if (onClick != null) modifier.clickable(onClick = onClick) else modifier
    if (b == null) Box(m.heightIn(min = 120.dp).background(MaterialTheme.colorScheme.surfaceVariant))
    else Image(b, contentDescription = "Ảnh đính kèm", modifier = m, contentScale = contentScale)
}

/**
 * Xem ảnh toàn màn hình: vuốt ngang chuyển ảnh, chụm hai ngón (hoặc chạm đúp) để phóng to, kéo để xem chỗ khác.
 * Ảnh giữ đúng tỉ lệ, không cắt.
 */
@Composable
fun ImageViewer(urls: List<String>, start: Int, onDismiss: () -> Unit) {
    Dialog(onDismissRequest = onDismiss, properties = DialogProperties(usePlatformDefaultWidth = false)) {
        val pager = rememberPagerState(initialPage = start) { urls.size }
        Box(Modifier.fillMaxSize().background(Color.Black)) {
            HorizontalPager(pager, Modifier.fillMaxSize(), userScrollEnabled = true) { page ->
                ZoomableImage(urls[page])
            }
            Row(Modifier.fillMaxWidth().statusBarsPadding().padding(8.dp), verticalAlignment = Alignment.CenterVertically) {
                Text("${pager.currentPage + 1}/${urls.size}", color = Color.White, modifier = Modifier.weight(1f).padding(8.dp))
                TextButton(onClick = onDismiss) { Text("✕ Đóng", color = Color.White, style = MaterialTheme.typography.titleMedium) }
            }
            Text("Chụm hai ngón hoặc chạm đúp để phóng to", color = Color.White.copy(alpha = 0.7f),
                style = MaterialTheme.typography.bodySmall,
                modifier = Modifier.align(Alignment.BottomCenter).navigationBarsPadding().padding(12.dp))
        }
    }
}

@Composable
private fun ZoomableImage(url: String) {
    var scale by remember(url) { mutableFloatStateOf(1f) }
    var offset by remember(url) { mutableStateOf(Offset.Zero) }
    Box(
        Modifier.fillMaxSize().clipToBounds()
            .pointerInput(url) {
                detectTapGestures(onDoubleTap = {
                    if (scale > 1f) { scale = 1f; offset = Offset.Zero } else scale = 2.5f
                })
            }
            .pointerInput(url) {
                // Chỉ giữ cử chỉ khi đang phóng to hoặc chụm 2 ngón, để vuốt ngang vẫn chuyển được ảnh
                awaitEachGesture {
                    awaitFirstDown(requireUnconsumed = false)
                    do {
                        val event = awaitPointerEvent()
                        val zoom = event.calculateZoom()
                        val pan = event.calculatePan()
                        if (scale > 1f || event.changes.size > 1) {
                            scale = (scale * zoom).coerceIn(1f, 6f)
                            offset = if (scale == 1f) Offset.Zero else offset + pan
                            event.changes.forEach { if (it.positionChanged()) it.consume() }
                        }
                    } while (event.changes.any { it.pressed })
                }
            },
        contentAlignment = Alignment.Center,
    ) {
        RemoteImage(
            url, Modifier.fillMaxSize().graphicsLayer {
                scaleX = scale; scaleY = scale; translationX = offset.x; translationY = offset.y
            },
            contentScale = ContentScale.Fit, maxSide = 2560,
        )
    }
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
