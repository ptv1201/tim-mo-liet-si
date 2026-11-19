package vn.timmolietsi.app.presentation.app

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Box
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Surface
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.staticCompositionLocalOf
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalUriHandler
import androidx.compose.ui.text.style.TextAlign
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.compose.LifecycleEventEffect
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.BuildConfig
import vn.timmolietsi.app.domain.model.AppConfig
import vn.timmolietsi.app.domain.repository.ConfigRepository
import vn.timmolietsi.app.domain.usecase.CheckAppVersionUseCase
import vn.timmolietsi.app.domain.usecase.DEFAULT_POST_TIPS
import vn.timmolietsi.app.domain.usecase.UpdateNeed
import vn.timmolietsi.app.presentation.common.MviViewModel
import vn.timmolietsi.app.presentation.common.appViewModel

/** Cấu hình máy chủ dùng chung cho mọi màn hình (VD lời khuyên đăng bài). */
val LocalAppConfig = staticCompositionLocalOf { AppConfig(postTips = DEFAULT_POST_TIPS) }

data class GateState(
    val config: AppConfig = AppConfig(postTips = DEFAULT_POST_TIPS),
    val update: UpdateNeed = UpdateNeed.NONE,
    val dismissedOptional: Boolean = false,
)

sealed interface GateAction {
    data object Refresh : GateAction
    data object DismissOptional : GateAction
}

class AppGateViewModel(
    private val repo: ConfigRepository,
    private val check: CheckAppVersionUseCase,
    private val versionCode: Int,
) : MviViewModel<GateState, GateAction, Unit>(GateState()) {
    override fun onAction(action: GateAction) {
        when (action) {
            // Mất mạng thì giữ cấu hình cũ/mặc định, không chặn người dùng
            GateAction.Refresh -> launch {
                val cfg = repo.appConfig().let { if (it.postTips.isEmpty()) it.copy(postTips = DEFAULT_POST_TIPS) else it }
                setState { copy(config = cfg, update = check(versionCode, cfg)) }
            }
            GateAction.DismissOptional -> setState { copy(dismissedOptional = true) }
        }
    }
}

/**
 * Bọc toàn bộ app: tải cấu hình máy chủ mỗi khi app được mở lại (ON_RESUME).
 * - Phiên bản quá cũ -> màn hình bắt buộc cập nhật.
 * - Có bản mới -> thanh nhắc nhẹ, bỏ qua được.
 * - Thông báo chung từ máy chủ -> thanh thông báo.
 */
@Composable
fun AppGate(content: @Composable () -> Unit) {
    val vm = appViewModel { AppGateViewModel(it.configRepository, CheckAppVersionUseCase(), BuildConfig.VERSION_CODE) }
    val s by vm.state.collectAsStateWithLifecycle()
    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) { vm.onAction(GateAction.Refresh) }
    val uri = LocalUriHandler.current

    if (s.update == UpdateNeed.REQUIRED) {
        Box(Modifier.fillMaxSize().systemBarsPadding().padding(24.dp), contentAlignment = Alignment.Center) {
            Column(horizontalAlignment = Alignment.CenterHorizontally, verticalArrangement = Arrangement.spacedBy(12.dp)) {
                Text("Cần cập nhật ứng dụng", style = MaterialTheme.typography.headlineSmall)
                Text("Phiên bản bạn đang dùng đã cũ và không còn tương thích với máy chủ. Vui lòng cập nhật để tiếp tục.",
                    textAlign = TextAlign.Center)
                Button(onClick = { if (s.config.updateUrl.isNotBlank()) uri.openUri(s.config.updateUrl) }) { Text("Cập nhật") }
            }
        }
        return
    }
    CompositionLocalProvider(LocalAppConfig provides s.config) {
        Column(Modifier.fillMaxSize()) {
            if (s.update == UpdateNeed.OPTIONAL && !s.dismissedOptional) {
                Banner("Đã có phiên bản mới của ứng dụng.", "Cập nhật", onAction = { uri.openUri(s.config.updateUrl) },
                    onDismiss = { vm.onAction(GateAction.DismissOptional) })
            }
            if (s.config.announcement.isNotBlank()) Banner(s.config.announcement)
            Box(Modifier.weight(1f)) { content() }
        }
    }
}

@Composable
private fun Banner(text: String, action: String? = null, onAction: () -> Unit = {}, onDismiss: (() -> Unit)? = null) {
    Surface(color = MaterialTheme.colorScheme.secondaryContainer, modifier = Modifier.fillMaxWidth().systemBarsPadding()) {
        Column(Modifier.padding(horizontal = 12.dp, vertical = 6.dp)) {
            Text(text, style = MaterialTheme.typography.bodySmall)
            if (action != null || onDismiss != null) {
                androidx.compose.foundation.layout.Row {
                    if (action != null) TextButton(onClick = onAction) { Text(action) }
                    if (onDismiss != null) TextButton(onClick = onDismiss) { Text("Để sau") }
                }
            }
        }
    }
}

