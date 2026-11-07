package vn.timmolietsi.app.ui

import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.imePadding
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.text.KeyboardOptions
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.FilterChip
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateMapOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.text.input.KeyboardType
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.launch
import org.json.JSONObject
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.Post

/** Trường của form: khóa API, nhãn, có phải số năm không, chỉ hiện cho loại bài nào (null = cả hai). */
private data class F(val key: String, val label: String, val year: Boolean = false, val onlyFor: String? = null, val multiline: Boolean = false)

private val MARTYR_FIELDS = listOf(
    F("martyr_name", "Họ tên liệt sĩ *"),
    F("aliases", "Tên gọi khác (cách nhau bằng dấu phẩy)"),
    F("birth_year", "Năm sinh", year = true),
    F("hometown_commune", "Quê quán – xã/phường"),
    F("hometown_district", "Quê quán – huyện/quận"),
    F("hometown_province", "Quê quán – tỉnh/thành (tên cũ cũng được)"),
    F("father_name", "Tên cha", onlyFor = "seeking"),
    F("mother_name", "Tên mẹ", onlyFor = "seeking"),
    F("unit", "Đơn vị (VD: Trung đoàn 24, E24, F304)"),
    F("enlist_year", "Năm nhập ngũ", year = true, onlyFor = "seeking"),
    F("death_year", "Năm hy sinh", year = true),
    F("death_date", "Ngày hy sinh (nếu biết)", onlyFor = "seeking"),
    F("death_place", "Nơi hy sinh"),
    F("known_burial", "Nơi an táng đã biết (nếu có)", onlyFor = "seeking"),
)
private val GRAVE_FIELDS = listOf(
    F("cemetery", "Tên nghĩa trang *"),
    F("grave_location", "Vị trí mộ (khu / hàng / số mộ)"),
    F("inscription", "Thông tin ghi trên bia", multiline = true),
)

private fun Post.valueOf(key: String): String = when (key) {
    "martyr_name" -> martyrName; "aliases" -> aliases; "birth_year" -> birthYear?.toString() ?: ""
    "hometown_commune" -> commune; "hometown_district" -> district; "hometown_province" -> province
    "father_name" -> fatherName; "mother_name" -> motherName; "unit" -> unit
    "enlist_year" -> enlistYear?.toString() ?: ""; "death_year" -> deathYear?.toString() ?: ""
    "death_date" -> deathDate; "death_place" -> deathPlace; "known_burial" -> knownBurial; "cemetery" -> cemetery
    "grave_location" -> graveLocation; "inscription" -> inscription; else -> ""
}

@Composable
fun EditPostScreen(api: Api, editId: Long?, back: () -> Unit, onSaved: (Long) -> Unit) {
    var kind by remember { mutableStateOf("seeking") }
    var title by remember { mutableStateOf("") }
    var body by remember { mutableStateOf("") }
    val values = remember { mutableStateMapOf<String, String>() }
    var busy by remember { mutableStateOf(false) }
    var error by remember { mutableStateOf<String?>(null) }
    var loaded by remember { mutableStateOf(editId == null) }
    val scope = rememberCoroutineScope()

    LaunchedEffect(editId) {
        if (editId != null) {
            try {
                val p = api.post(editId)
                kind = p.kind; title = p.title; body = p.body
                (MARTYR_FIELDS + GRAVE_FIELDS).forEach { values[it.key] = p.valueOf(it.key) }
                loaded = true
            } catch (e: Exception) { error = e.message }
        }
    }

    Scaffold(topBar = { TopBar(if (editId == null) "Đăng bài mới" else "Sửa bài", back) }) { inner ->
        if (!loaded) { if (error != null) ErrorText(error) else Loading(); return@Scaffold }
        Column(
            Modifier.fillMaxSize().padding(inner).imePadding().verticalScroll(rememberScrollState()).padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(8.dp),
        ) {
            if (editId == null) {
                Text("Bạn đăng bài để:", style = MaterialTheme.typography.titleSmall)
                Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilterChip(kind == "seeking", { kind = "seeking" }, label = { Text("Tìm mộ người thân") })
                    FilterChip(kind == "providing", { kind = "providing" }, label = { Text("Cung cấp thông tin mộ") })
                }
            }
            Text(
                if (kind == "seeking") "Chỉ cần điền những gì bạn biết. Càng nhiều thông tin, hệ thống càng dễ tìm ra kết quả khớp."
                else "Hãy ghi chính xác thông tin trên bia mộ. Đừng đăng số điện thoại – người kiểm duyệt sẽ kết nối các bên.",
                style = MaterialTheme.typography.bodySmall,
            )
            OutlinedTextField(title, { title = it }, Modifier.fillMaxWidth(), label = { Text("Tiêu đề *") }, singleLine = true)
            SectionTitle("Thông tin liệt sĩ")
            MARTYR_FIELDS.filter { it.onlyFor == null || it.onlyFor == kind }.forEach { FieldInput(it, values) }
            if (kind == "providing") {
                SectionTitle("Thông tin phần mộ")
                GRAVE_FIELDS.forEach { FieldInput(it, values) }
            }
            SectionTitle("Mô tả thêm")
            OutlinedTextField(
                body, { body = it }, Modifier.fillMaxWidth(), minLines = 4,
                label = { Text("Kể thêm: thư từ, giấy báo tử, lời kể của đồng đội…") },
            )
            Text("Ảnh bia mộ / giấy tờ có thể thêm sau khi đăng, ở màn hình chi tiết bài.", style = MaterialTheme.typography.bodySmall)
            ErrorText(error)
            Button(
                enabled = !busy && title.isNotBlank(),
                modifier = Modifier.fillMaxWidth(),
                onClick = {
                    val data = JSONObject().put("title", title.trim()).put("body", body.trim())
                    if (editId == null) data.put("kind", kind)
                    val fields = MARTYR_FIELDS.filter { it.onlyFor == null || it.onlyFor == kind } +
                        if (kind == "providing") GRAVE_FIELDS else emptyList()
                    for (f in fields) {
                        val v = values[f.key].orEmpty().trim()
                        if (f.year) {
                            if (v.isEmpty()) data.put(f.key, JSONObject.NULL)
                            else v.toIntOrNull()?.let { data.put(f.key, it) } ?: run { error = "${f.label}: cần nhập số năm"; return@Button }
                        } else data.put(f.key, v)
                    }
                    busy = true
                    error = null
                    scope.launch {
                        try {
                            val saved = if (editId == null) api.createPost(data) else api.updatePost(editId, data)
                            onSaved(saved.id)
                        } catch (e: Exception) {
                            error = e.message
                        } finally { busy = false }
                    }
                },
            ) { Text(if (editId == null) "Đăng bài" else "Lưu thay đổi") }
        }
    }
}

@Composable
private fun FieldInput(f: F, values: MutableMap<String, String>) {
    OutlinedTextField(
        values[f.key].orEmpty(), { values[f.key] = if (f.year) it.filter(Char::isDigit).take(4) else it },
        Modifier.fillMaxWidth(), label = { Text(f.label) }, singleLine = !f.multiline, minLines = if (f.multiline) 3 else 1,
        keyboardOptions = if (f.year) KeyboardOptions(keyboardType = KeyboardType.Number) else KeyboardOptions.Default,
    )
}
