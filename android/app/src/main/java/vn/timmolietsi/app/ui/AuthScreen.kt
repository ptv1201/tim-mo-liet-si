package vn.timmolietsi.app.ui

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
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.text.input.PasswordVisualTransformation
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import vn.timmolietsi.app.BuildConfig
import vn.timmolietsi.app.data.Api

const val TERMS_TEXT =
    "Tôi đồng ý để ứng dụng xử lý dữ liệu cá nhân tôi cung cấp nhằm hỗ trợ tìm mộ liệt sĩ, theo Nghị định 13/2023/NĐ-CP. " +
        "Số điện thoại và email của tôi không được công khai; thông tin liên hệ chỉ được chuyển cho bên kia khi tôi đồng ý. " +
        "Nội dung bài viết có thể được xử lý tự động (đã che số điện thoại, email, địa chỉ) để gợi ý kết quả khớp. " +
        "Tôi có thể xóa tài khoản và toàn bộ dữ liệu bất cứ lúc nào."

@Composable
fun AuthScreen(api: Api, onDone: () -> Unit) {
    var register by remember { mutableStateOf(false) }
    var email by remember { mutableStateOf("") }
    var password by remember { mutableStateOf("") }
    var name by remember { mutableStateOf("") }
    var terms by remember { mutableStateOf(false) }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    val scope = rememberCoroutineScope()

    Column(
        Modifier.fillMaxSize().systemBarsPadding().imePadding().verticalScroll(rememberScrollState()).padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally,
    ) {
        Text("Tìm mộ liệt sĩ", style = MaterialTheme.typography.headlineMedium, color = MaterialTheme.colorScheme.primary)
        Text("Kết nối thân nhân với người biết thông tin phần mộ", style = MaterialTheme.typography.bodyMedium)
        if (register) {
            OutlinedTextField(name, { name = it }, Modifier.fillMaxWidth(), label = { Text("Tên hiển thị") }, singleLine = true)
        }
        OutlinedTextField(
            email, { email = it.trim() }, Modifier.fillMaxWidth(), label = { Text("Email") }, singleLine = true,
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Email),
        )
        OutlinedTextField(
            password, { password = it }, Modifier.fillMaxWidth(), label = { Text("Mật khẩu (tối thiểu 8 ký tự)") },
            singleLine = true, visualTransformation = PasswordVisualTransformation(),
            keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Password),
        )
        if (register) {
            Row(verticalAlignment = Alignment.Top) {
                Checkbox(terms, { terms = it })
                Text(TERMS_TEXT, style = MaterialTheme.typography.bodySmall, modifier = Modifier.padding(top = 12.dp))
            }
        }
        ErrorText(error)
        Button(
            onClick = {
                busy = true
                error = null
                scope.launch {
                    try {
                        if (register) api.register(email, password, name, terms) else api.login(email, password)
                        onDone()
                    } catch (e: Exception) {
                        error = e.message
                    } finally {
                        busy = false
                    }
                }
            },
            enabled = !busy && email.isNotBlank() && password.isNotBlank() && (!register || (name.isNotBlank() && terms)),
            modifier = Modifier.fillMaxWidth(),
        ) { Text(if (register) "Đăng ký" else "Đăng nhập") }
        TextButton(onClick = { register = !register; error = null }) {
            Text(if (register) "Đã có tài khoản? Đăng nhập" else "Chưa có tài khoản? Đăng ký")
        }
        ScamWarning()
        if (BuildConfig.DEBUG) ServerUrlEditor(api)
    }
}

/** Chỉ bản debug: đổi địa chỉ backend (127.0.0.1 qua adb reverse, IP LAN, hoặc tên miền). */
@Composable
private fun ServerUrlEditor(api: Api) {
    var editing by remember { mutableStateOf(false) }
    var url by remember { mutableStateOf(api.serverUrl) }
    if (!editing) {
        TextButton(onClick = { editing = true }) {
            Text("Máy chủ: ${api.serverUrl}", style = MaterialTheme.typography.bodySmall)
        }
        return
    }
    OutlinedTextField(
        url, { url = it.trim() }, Modifier.fillMaxWidth(), singleLine = true,
        label = { Text("Địa chỉ API (VD: http://192.168.1.49:8000/api/)") },
        keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Uri),
    )
    Row {
        TextButton(onClick = { api.setServerUrl(url); url = api.serverUrl; editing = false }) { Text("Lưu") }
        TextButton(onClick = { url = api.serverUrl; editing = false }) { Text("Hủy") }
    }
}
