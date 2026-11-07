package vn.timmolietsi.app.data

import org.json.JSONObject

private fun JSONObject.str(k: String): String = if (isNull(k)) "" else optString(k, "")
private fun JSONObject.intOrNull(k: String): Int? = if (isNull(k) || !has(k)) null else optInt(k)

data class Page<T>(val items: List<T>, val hasNext: Boolean, val warning: String = "")

data class Province(val code: String, val name: String)

data class Me(val email: String, val displayName: String, val phone: String, val isStaff: Boolean) {
    companion object {
        fun from(o: JSONObject) = Me(o.str("email"), o.str("display_name"), o.str("phone"), o.optBoolean("is_staff"))
    }
}

data class Author(val id: Long, val name: String)

data class Post(
    val id: Long,
    val kind: String,
    val status: String,
    val title: String,
    val body: String,
    val author: Author,
    val isOwner: Boolean,
    val martyrName: String,
    val aliases: String,
    val birthYear: Int?,
    val deathYear: Int?,
    val deathDate: String,
    val enlistYear: Int?,
    val commune: String,
    val district: String,
    val province: String,
    val fatherName: String,
    val motherName: String,
    val unit: String,
    val deathPlace: String,
    val knownBurial: String,
    val cemetery: String,
    val graveLocation: String,
    val inscription: String,
    val scamFlag: Boolean,
    val commentCount: Int,
    val images: List<String>,
    val createdAt: String,
) {
    val isSeeking get() = kind == "seeking"
    val kindLabel get() = if (isSeeking) "Thân nhân tìm mộ" else "Cung cấp thông tin mộ"
    val statusLabel get() = when (status) { "resolved" -> "Đã tìm thấy"; "hidden" -> "Đã ẩn"; else -> "Đang mở" }
    val hometown get() = listOf(commune, district, province).filter { it.isNotBlank() }.joinToString(", ")

    companion object {
        fun from(o: JSONObject): Post {
            val a = o.optJSONObject("author")
            val imgs = o.optJSONArray("images")
            return Post(
                id = o.getLong("id"), kind = o.str("kind"), status = o.str("status"), title = o.str("title"),
                body = o.str("body"),
                author = Author(a?.optLong("id") ?: 0, a?.optString("display_name") ?: "Ẩn danh"),
                isOwner = o.optBoolean("is_owner"),
                martyrName = o.str("martyr_name"), aliases = o.str("aliases"),
                birthYear = o.intOrNull("birth_year"), deathYear = o.intOrNull("death_year"),
                enlistYear = o.intOrNull("enlist_year"), deathDate = o.str("death_date"),
                commune = o.str("hometown_commune"), district = o.str("hometown_district"),
                province = o.str("hometown_province"), fatherName = o.str("father_name"),
                motherName = o.str("mother_name"), unit = o.str("unit"), deathPlace = o.str("death_place"),
                knownBurial = o.str("known_burial"), cemetery = o.str("cemetery"),
                graveLocation = o.str("grave_location"), inscription = o.str("inscription"),
                scamFlag = o.optBoolean("scam_flag"), commentCount = o.optInt("comment_count"),
                images = imgs?.map { it.str("image") } ?: emptyList(),
                createdAt = o.str("created_at").take(10),
            )
        }
    }
}

data class Comment(val id: Long, val parent: Long?, val author: Author, val body: String, val scamFlag: Boolean, val createdAt: String) {
    companion object {
        fun from(o: JSONObject): Comment {
            val a = o.optJSONObject("author")
            return Comment(
                o.getLong("id"), if (o.isNull("parent")) null else o.getLong("parent"),
                Author(a?.optLong("id") ?: 0, a?.optString("display_name") ?: "Ẩn danh"),
                o.str("body"), o.optBoolean("scam_flag"), o.str("created_at").take(16).replace("T", " "),
            )
        }
    }
}

data class AppNotification(val id: Long, val kind: String, val title: String, val body: String, val isRead: Boolean,
                           val postId: Long?, val matchId: Long?, val createdAt: String) {
    companion object {
        fun from(o: JSONObject): AppNotification {
            val d = o.optJSONObject("data") ?: JSONObject()
            return AppNotification(
                o.getLong("id"), o.str("kind"), o.str("title"), o.str("body"), o.optBoolean("is_read"),
                if (d.has("post_id")) d.getLong("post_id") else null,
                if (d.has("match_id")) d.getLong("match_id") else null,
                o.str("created_at").take(16).replace("T", " "),
            )
        }
    }
}

data class Match(
    val id: Long,
    val reason: String,
    val myPostTitle: String,
    val otherTitle: String,
    val otherName: String,
    val otherCemetery: String,
    val otherGrave: String,
    val otherSource: String,
    val otherPostId: Long?,
    val myConsent: Boolean,
    val contactShared: Boolean,
) {
    companion object {
        fun from(o: JSONObject): Match {
            val mine = o.optJSONObject("my_post")
            val other = o.optJSONObject("other") ?: JSONObject()
            return Match(
                id = o.getLong("id"), reason = o.str("llm_reason"),
                myPostTitle = mine?.str("title") ?: "",
                otherTitle = other.str("title"), otherName = other.str("martyr_name"),
                otherCemetery = other.str("cemetery"), otherGrave = other.str("grave_location"),
                otherSource = other.str("source"),
                otherPostId = if (other.str("type") == "post") other.optLong("id") else null,
                myConsent = o.optBoolean("my_consent"), contactShared = !o.isNull("contact_shared_at"),
            )
        }
    }
}
