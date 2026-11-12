package vn.timmolietsi.app.presentation.auth

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.systemBarsPadding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.Checkbox
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import vn.timmolietsi.app.BuildConfig
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.presentation.common.CollectEffects
import vn.timmolietsi.app.presentation.common.ErrorText
import vn.timmolietsi.app.presentation.common.Picker
import vn.timmolietsi.app.presentation.common.ScamWarning
import vn.timmolietsi.app.presentation.common.appViewModel

const val TERMS_TEXT =
    "Tôi đồng ý để ứng dụng xử lý dữ liệu cá nhân tôi cung cấp nhằm hỗ trợ tìm mộ liệt sĩ, theo Nghị định 13/2023/NĐ-CP. " +
        "Số điện thoại và email của tôi không được công khai; thông tin liên hệ chỉ được chuyển cho bên kia khi tôi đồng ý. " +
        "Bài đăng được người kiểm duyệt xem trước khi hiển thị công khai. Tôi có thể xóa tài khoản và toàn bộ dữ liệu bất cứ lúc nào."

@Composable
fun AuthScreen(onLoggedIn: () -> Unit) {
    val vm = appViewModel { AuthViewModel(it.login, it.register, it.authRepository) }
    val s by vm.state.collectAsStateWithLifecycle()
    CollectEffects(vm.effects) { if (it == AuthEffect.LoggedIn) onLoggedIn() }

    Column(
        Modifier.fillMaxSize().systemBarsPadding().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("Tìm mộ liệt sĩ", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
        Text("Kết nối thân nhân với người biết thông tin phần mộ", style = MaterialTheme.typography.bodyMedium)
        if (s.registerMode) {
            OutlinedTextField(s.displayName, { vm.onAction(AuthAction.DisplayName(it)) }, Modifier.fillMaxWidth(),
                label = { Text("Tên hiển thị") }, singleLine = true)
        }
        OutlinedTextField(
            s.email, { vm.onAction(AuthAction.Email(it)) }, Modifier.fillMaxWidth(), label = { Text("Email") },
            singleLine = true, keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
        )
        OutlinedTextField(
            s.password, { vm.onAction(AuthAction.Password(it)) }, Modifier.fillMaxWidth(),
            label = { Text("Mật khẩu (tối thiểu 8 ký tự)") }, singleLine = true,
            visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
        )
        if (s.registerMode) {
            Picker("Bạn là", ProviderRole.entries, s.role, { it.label }) { r -> r?.let { vm.onAction(AuthAction.Role(it)) } }
            Row(verticalAlignment = Alignment.Top) {
                Checkbox(s.acceptTerms, { vm.onAction(AuthAction.AcceptTerms(it)) })
                Text(TERMS_TEXT, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 12.dp))
            }
        }
        ErrorText(s.error)
        Button(onClick = { vm.onAction(AuthAction.Submit) }, enabled = s.canSubmit, modifier = Modifier.fillMaxWidth()) {
            Text(if (s.registerMode) "Đăng ký" else "Đăng nhập")
        }
        TextButton(onClick = { vm.onAction(AuthAction.ToggleMode) }) {
            Text(if (s.registerMode) "Đã có tài khoản? Đăng nhập" else "Chưa có tài khoản? Đăng ký")
        }
        ScamWarning()
        if (BuildConfig.DEBUG) ServerUrlEditor(s.serverUrl) { vm.onAction(AuthAction.SaveServerUrl(it)) }
    }
}

/** Chỉ bản debug: đổi địa chỉ backend (127.0.0.1 qua adb reverse, IP LAN, hoặc tên miền). */
@Composable
private fun ServerUrlEditor(current: String, onSave: (String) -> Unit) {
    var editing by remember { mutableStateOf(false) }
    var url by remember(current) { mutableStateOf(current) }
    if (!editing) {
        TextButton(onClick = { editing = true }) { Text("Máy chủ: $current", style = MaterialTheme.typography.bodySmall) }
        return
    }
    OutlinedTextField(
        url, { url = it.trim() }, Modifier.fillMaxWidth(), singleLine = true,
        label = { Text("Địa chỉ API (VD: http://192.168.1.49:8000/api/)") },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
    )
    Row {
        TextButton(onClick = { onSave(url); editing = false }) { Text("Lưu") }
        TextButton(onClick = { url = current; editing = false }) { Text("Hủy") }
    }
}
