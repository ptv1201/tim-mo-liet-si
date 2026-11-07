package vn.timmolietsi.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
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
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.Me
import vn.timmolietsi.app.data.Post

@Composable
fun ProfileScreen(api: Api, back: () -> Unit, openPost: (Long) -> Unit, onLoggedOut: () -> Unit) {
    var me by remember { mutableStateOf<Me?>(null) }
    var name by remember { mutableStateOf("") }
    var phone by remember { mutableStateOf("") }
    var myPosts by remember { mutableStateOf<List<Post>>(emptyList()) }
    var error by remember { mutableStateOf<String?>(null) }
    var info by remember { mutableStateOf<String?>(null) }
    var confirmDelete by remember { mutableStateOf(false) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(Unit) {
        try {
            val m = api.me()
            me = m; name = m.displayName; phone = m.phone
            myPosts = api.posts(mine = true).items
        } catch (e: Exception) { error = e.message }
    }

    Scaffold(topBar = { TopBar("Tài khoản", back) }) { inner ->
        val m = me
        if (m == null) { if (error != null) ErrorText(error) else Loading(); return@Scaffold }
        Column(
            Modifier.fillMaxSize().padding(inner).verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            Text(m.email, style = MaterialTheme.typography.bodyMedium)
            OutlinedTextField(name, { name = it }, Modifier.fillMaxWidth(), label = { Text("Tên hiển thị") }, singleLine = true)
            OutlinedTextField(
                phone, { phone = it }, Modifier.fillMaxWidth(), singleLine = true,
                label = { Text("Số điện thoại (không công khai)") },
                keyboardOptions = KeyboardOptions(keyboardType = KeyboardType.Phone),
            )
            Text(
                "Số điện thoại chỉ người kiểm duyệt thấy, và chỉ được chuyển cho bên kia khi bạn bấm \"Đồng ý kết nối\".",
                style = MaterialTheme.typography.bodySmall,
            )
            ErrorText(error)
            info?.let { Text(it) }
            Button(onClick = {
                scope.launch {
                    try { api.updateMe(name.trim(), phone.trim()); info = "Đã lưu." } catch (e: Exception) { error = e.message }
                }
            }) { Text("Lưu") }

            SectionTitle("Bài của tôi (${myPosts.size})")
            myPosts.forEach { p -> PostCard(p) { openPost(p.id) } }

            SectionTitle("Phiên đăng nhập")
            OutlinedButton(onClick = { scope.launch { api.logout(); onLoggedOut() } }) { Text("Đăng xuất") }
            TextButton(onClick = { confirmDelete = true }) {
                Text("Xóa tài khoản và toàn bộ dữ liệu", color = MaterialTheme.colorScheme.error)
            }
        }
    }

    if (confirmDelete) ConfirmDialog(
        "Xóa tài khoản?",
        "Tài khoản, bài đăng, bình luận và thông báo của bạn sẽ bị xóa vĩnh viễn, không thể khôi phục.",
        "Xóa vĩnh viễn", { confirmDelete = false },
    ) {
        confirmDelete = false
        scope.launch {
            try { api.deleteAccount(); onLoggedOut() } catch (e: Exception) { error = e.message }
        }
    }
}
