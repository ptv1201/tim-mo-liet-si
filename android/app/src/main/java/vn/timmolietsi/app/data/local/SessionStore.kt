package vn.timmolietsi.app.data.local

import android.content.Context
import vn.timmolietsi.app.BuildConfig

/** Lưu token đăng nhập và địa chỉ máy chủ (SharedPreferences, chế độ riêng của app). */
class SessionStore(context: Context) {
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
