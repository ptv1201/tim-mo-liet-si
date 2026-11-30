package vn.timmolietsi.app.data.remote

import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import vn.timmolietsi.app.data.local.SessionStore
import vn.timmolietsi.app.domain.DomainException
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

/**
 * Client REST tối giản bằng HttpURLConnection + org.json (có sẵn trong Android, không cần thư viện ngoài).
 * Chuyển mọi lỗi HTTP/mạng thành [DomainException] có thông điệp tiếng Việt.
 */
class HttpClient(private val session: SessionStore) {
    val baseUrl: String get() = session.baseUrl

    suspend fun get(path: String, query: Map<String, Any?> = emptyMap()): String =
        request("GET", path + queryString(query), null)

    suspend fun post(path: String, body: JSONObject? = null): String = request("POST", path, body ?: JSONObject())
    suspend fun patch(path: String, body: JSONObject): String = request("PATCH", path, body)
    suspend fun delete(path: String): String = request("DELETE", path, null)

    suspend fun getJson(path: String, query: Map<String, Any?> = emptyMap()) = JSONObject(get(path, query))
    suspend fun getArray(path: String) = JSONArray(get(path))

    private fun queryString(q: Map<String, Any?>): String {
        val parts = q.filterValues { it != null && it.toString().isNotBlank() }
            .map { (k, v) -> "$k=" + URLEncoder.encode(v.toString(), "UTF-8") }
        return if (parts.isEmpty()) "" else "?" + parts.joinToString("&")
    }

    private suspend fun request(method: String, path: String, body: JSONObject?): String = withContext(Dispatchers.IO) {
        val conn = URL(baseUrl + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = method
            conn.connectTimeout = 15_000
            conn.readTimeout = 30_000
            conn.setRequestProperty("Accept", "application/json")
            session.token?.let { conn.setRequestProperty("Authorization", "Token $it") }
            if (body != null) {
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json; charset=utf-8")
                conn.outputStream.use { it.write(body.toString().toByteArray(Charsets.UTF_8)) }
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            if (code !in 200..299) throw toError(text, code)
            text
        } catch (e: DomainException) {
            throw e
        } catch (e: IOException) {
            throw DomainException("Không kết nối được máy chủ ($baseUrl). Kiểm tra mạng và thử lại.", DomainException.Kind.NETWORK)
        } finally {
            conn.disconnect()
        }
    }

    suspend fun upload(path: String, field: String, bytes: ByteArray, mime: String, fileName: String) = withContext(Dispatchers.IO) {
        val boundary = "----timmo" + System.currentTimeMillis()
        val conn = URL(baseUrl + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.connectTimeout = 15_000
            conn.readTimeout = 60_000
            session.token?.let { conn.setRequestProperty("Authorization", "Token $it") }
            conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            conn.outputStream.use { out ->
                out.write("--$boundary\r\nContent-Disposition: form-data; name=\"$field\"; filename=\"$fileName\"\r\nContent-Type: $mime\r\n\r\n".toByteArray())
                out.write(bytes)
                out.write("\r\n--$boundary--\r\n".toByteArray())
            }
            val code = conn.responseCode
            if (code !in 200..299) {
                throw toError(conn.errorStream?.bufferedReader()?.use { it.readText() } ?: "", code)
            }
        } catch (e: DomainException) {
            throw e
        } catch (e: IOException) {
            throw DomainException("Tải ảnh thất bại. Kiểm tra mạng và thử lại.", DomainException.Kind.NETWORK)
        } finally {
            conn.disconnect()
        }
    }

    /** Gửi form multipart gồm các trường chữ + một file, trả về nội dung phản hồi (VD tải file Excel để nhập). */
    suspend fun uploadForm(
        path: String, fields: Map<String, String>, fileField: String, bytes: ByteArray, mime: String, fileName: String,
    ): String = withContext(Dispatchers.IO) {
        val boundary = "----timmo" + System.currentTimeMillis()
        val conn = URL(baseUrl + path).openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.connectTimeout = 15_000
            conn.readTimeout = 120_000  // đọc thử file lớn có thể mất vài chục giây
            conn.setRequestProperty("Accept", "application/json")
            session.token?.let { conn.setRequestProperty("Authorization", "Token $it") }
            conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            conn.outputStream.use { out ->
                fields.forEach { (k, v) ->
                    out.write("--$boundary\r\nContent-Disposition: form-data; name=\"$k\"\r\n\r\n$v\r\n".toByteArray(Charsets.UTF_8))
                }
                out.write(("--$boundary\r\nContent-Disposition: form-data; name=\"$fileField\"; filename=\"$fileName\"\r\n" +
                    "Content-Type: $mime\r\n\r\n").toByteArray(Charsets.UTF_8))
                out.write(bytes)
                out.write("\r\n--$boundary--\r\n".toByteArray())
            }
            val code = conn.responseCode
            val stream = if (code in 200..299) conn.inputStream else conn.errorStream
            val text = stream?.bufferedReader(Charsets.UTF_8)?.use { it.readText() } ?: ""
            if (code !in 200..299) throw toError(text, code)
            text
        } catch (e: DomainException) {
            throw e
        } catch (e: IOException) {
            throw DomainException("Tải file thất bại. Kiểm tra mạng và thử lại.", DomainException.Kind.NETWORK)
        } finally {
            conn.disconnect()
        }
    }

    suspend fun bytes(url: String): ByteArray = withContext(Dispatchers.IO) {
        val full = if (url.startsWith("http")) url else baseUrl.substringBefore("/api/") + url
        (URL(full).openConnection() as HttpURLConnection).run {
            connectTimeout = 15_000
            readTimeout = 30_000
            try { inputStream.use { it.readBytes() } } finally { disconnect() }
        }
    }

    /** Gom lỗi kiểu DRF ({"field": ["..."]} hoặc {"detail": "..."}) thành một thông điệp. */
    private fun toError(text: String, code: Int): DomainException {
        val kind = when (code) {
            401 -> DomainException.Kind.UNAUTHORIZED
            403 -> DomainException.Kind.FORBIDDEN
            400 -> DomainException.Kind.VALIDATION
            else -> DomainException.Kind.SERVER
        }
        if (code == 401) {
            // Token không còn hợp lệ (tài khoản bị xóa/khóa, đã đăng xuất ở nơi khác): xóa để các lần gọi sau,
            // kể cả đăng nhập lại, không gửi kèm token hỏng nữa.
            session.token = null
        }
        if (code == 401) return DomainException("Phiên đăng nhập đã hết hạn hoặc tài khoản bị khóa. Vui lòng đăng nhập lại.", kind)
        if (code == 429) return DomainException("Bạn thao tác quá nhanh, vui lòng thử lại sau ít phút.", kind)
        val msg = try {
            val o = JSONObject(text)
            o.keys().asSequence().joinToString("\n") { k ->
                when (val v = o.get(k)) {
                    is JSONArray -> (0 until v.length()).joinToString(" ") { v.getString(it) }
                    else -> v.toString()
                }
            }
        } catch (_: Exception) {
            ""
        }
        return DomainException(msg.ifBlank { "Lỗi máy chủ ($code)" }, kind)
    }
}
