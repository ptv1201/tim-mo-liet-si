package vn.timmolietsi.app.data

import android.content.Context
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import org.json.JSONArray
import org.json.JSONObject
import vn.timmolietsi.app.BuildConfig
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.net.URLEncoder

class ApiException(message: String, val code: Int = 0) : IOException(message)

/** Lưu token đăng nhập trong SharedPreferences (chế độ riêng của app). */
class Session(context: Context) {
    private val prefs = context.getSharedPreferences("session", Context.MODE_PRIVATE)
    var token: String?
        get() = prefs.getString("token", null)
        set(v) = prefs.edit().apply { if (v == null) remove("token") else putString("token", v) }.apply()

    /** Địa chỉ API; bản debug cho phép đổi ở màn hình đăng nhập. Luôn kết thúc bằng "/". */
    var baseUrl: String
        get() = prefs.getString("base_url", null)?.takeIf { BuildConfig.DEBUG } ?: BuildConfig.API_BASE_URL
        set(v) {
            val url = v.trim().let { if (it.endsWith("/")) it else "$it/" }
            prefs.edit().putString("base_url", url).apply()
        }
}

/**
 * Gọi REST API của backend Django bằng HttpURLConnection + org.json (có sẵn trong Android).
 * Mọi hàm là suspend và chạy trên Dispatchers.IO.
 */
class Api(private val session: Session) {
    private val baseUrl: String get() = session.baseUrl

    private suspend fun request(method: String, path: String, body: JSONObject? = null): String =
        withContext(Dispatchers.IO) {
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
                if (code !in 200..299) throw ApiException(errorMessage(text, code), code)
                text
            } catch (e: ApiException) {
                throw e
            } catch (e: IOException) {
                throw ApiException("Không kết nối được máy chủ ($baseUrl). Kiểm tra mạng và thử lại.")
            } finally {
                conn.disconnect()
            }
        }

    val serverUrl: String get() = baseUrl
    fun setServerUrl(url: String) { session.baseUrl = url }

    /** Gom thông báo lỗi kiểu DRF ({"field": ["..."]} hoặc {"detail": "..."}) thành một chuỗi. */
    private fun errorMessage(text: String, code: Int): String {
        if (code == 401) return "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại."
        if (code == 429) return "Bạn thao tác quá nhanh, vui lòng thử lại sau ít phút."
        return try {
            val o = JSONObject(text)
            o.keys().asSequence().joinToString("\n") { k ->
                when (val v = o.get(k)) {
                    is JSONArray -> (0 until v.length()).joinToString(" ") { v.getString(it) }
                    else -> v.toString()
                }
            }.ifBlank { "Lỗi máy chủ ($code)" }
        } catch (_: Exception) {
            "Lỗi máy chủ ($code)"
        }
    }

    private fun enc(s: String) = URLEncoder.encode(s, "UTF-8")

    // --- Tài khoản ---
    suspend fun login(email: String, password: String) {
        val r = JSONObject(request("POST", "auth/login/", JSONObject().put("email", email).put("password", password)))
        session.token = r.getString("token")
    }

    suspend fun register(email: String, password: String, name: String, acceptTerms: Boolean) {
        val body = JSONObject().put("email", email).put("password", password)
            .put("display_name", name).put("accept_terms", acceptTerms)
        session.token = JSONObject(request("POST", "auth/register/", body)).getString("token")
    }

    suspend fun logout() {
        runCatching { request("POST", "auth/logout/") }
        session.token = null
    }

    suspend fun me(): Me = Me.from(JSONObject(request("GET", "me/")))
    suspend fun updateMe(name: String, phone: String) {
        request("PATCH", "me/", JSONObject().put("display_name", name).put("phone", phone))
    }

    suspend fun deleteAccount() {
        request("DELETE", "me/")
        session.token = null
    }

    // --- Bài đăng ---
    suspend fun posts(q: String = "", kind: String = "", province: String = "", mine: Boolean = false, page: Int = 1): Page<Post> {
        val qs = buildList {
            add("page=$page")
            if (q.isNotBlank()) add("q=${enc(q)}")
            if (kind.isNotBlank()) add("kind=$kind")
            if (province.isNotBlank()) add("province=$province")
            if (mine) add("mine=1")
        }.joinToString("&")
        val o = JSONObject(request("GET", "posts/?$qs"))
        return Page(o.getJSONArray("results").map { Post.from(it) }, !o.isNull("next"), o.optString("warning"))
    }

    suspend fun post(id: Long): Post = Post.from(JSONObject(request("GET", "posts/$id/")))
    suspend fun createPost(data: JSONObject): Post = Post.from(JSONObject(request("POST", "posts/", data)))
    suspend fun updatePost(id: Long, data: JSONObject): Post = Post.from(JSONObject(request("PATCH", "posts/$id/", data)))
    suspend fun deletePost(id: Long) { request("DELETE", "posts/$id/") }

    suspend fun comments(postId: Long): List<Comment> =
        JSONObject(request("GET", "posts/$postId/comments/?page_size=200")).getJSONArray("results").map { Comment.from(it) }

    suspend fun addComment(postId: Long, body: String, parent: Long? = null): Comment {
        val o = JSONObject().put("body", body)
        if (parent != null) o.put("parent", parent)
        return Comment.from(JSONObject(request("POST", "posts/$postId/comments/", o)))
    }

    suspend fun reportPost(id: Long, reason: String) { request("POST", "posts/$id/report/", JSONObject().put("reason", reason)) }
    suspend fun reportComment(id: Long, reason: String) { request("POST", "comments/$id/report/", JSONObject().put("reason", reason)) }
    suspend fun blockUser(userId: Long) { request("POST", "users/$userId/block/") }

    // --- Thông báo & kết quả khớp ---
    suspend fun notifications(): List<AppNotification> =
        JSONObject(request("GET", "notifications/")).getJSONArray("results").map { AppNotification.from(it) }

    suspend fun unreadCount(): Int = JSONObject(request("GET", "notifications/unread_count/")).getInt("count")
    suspend fun markRead(id: Long) { request("POST", "notifications/$id/read/") }
    suspend fun markAllRead() { request("POST", "notifications/read_all/") }

    suspend fun matches(): List<Match> = JSONObject(request("GET", "matches/")).getJSONArray("results").map { Match.from(it) }
    suspend fun consent(id: Long): Match = Match.from(JSONObject(request("POST", "matches/$id/consent/")))

    /** Tải ảnh (multipart/form-data) lên bài đăng của chính mình. */
    suspend fun uploadImage(postId: Long, bytes: ByteArray, mime: String, fileName: String) = withContext(Dispatchers.IO) {
        val boundary = "----timmo" + System.currentTimeMillis()
        val conn = URL(baseUrl + "posts/$postId/images/").openConnection() as HttpURLConnection
        try {
            conn.requestMethod = "POST"
            conn.doOutput = true
            conn.connectTimeout = 15_000
            conn.readTimeout = 60_000
            session.token?.let { conn.setRequestProperty("Authorization", "Token $it") }
            conn.setRequestProperty("Content-Type", "multipart/form-data; boundary=$boundary")
            conn.outputStream.use { out ->
                out.write("--$boundary\r\nContent-Disposition: form-data; name=\"image\"; filename=\"$fileName\"\r\nContent-Type: $mime\r\n\r\n".toByteArray())
                out.write(bytes)
                out.write("\r\n--$boundary--\r\n".toByteArray())
            }
            val code = conn.responseCode
            if (code !in 200..299) {
                val text = conn.errorStream?.bufferedReader()?.use { it.readText() } ?: ""
                throw ApiException(errorMessage(text, code), code)
            }
        } catch (e: ApiException) {
            throw e
        } catch (e: IOException) {
            throw ApiException("Tải ảnh thất bại. Kiểm tra mạng và thử lại.")
        } finally {
            conn.disconnect()
        }
    }

    /** Tải nội dung ảnh (URL tuyệt đối từ API, hoặc đường dẫn /media/...). */
    suspend fun imageBytes(url: String): ByteArray = withContext(Dispatchers.IO) {
        val full = if (url.startsWith("http")) url else baseUrl.substringBefore("/api/") + url
        (URL(full).openConnection() as HttpURLConnection).run {
            connectTimeout = 15_000
            readTimeout = 30_000
            try { inputStream.use { it.readBytes() } } finally { disconnect() }
        }
    }

    suspend fun provinces(): List<Province> {
        val arr = JSONArray(request("GET", "provinces/"))
        return (0 until arr.length()).map { arr.getJSONObject(it).let { o -> Province(o.getString("code"), o.getString("name")) } }
    }
}

fun <T> JSONArray.map(f: (JSONObject) -> T): List<T> = (0 until length()).map { f(getJSONObject(it)) }
