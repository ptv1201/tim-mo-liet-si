package vn.timmolietsi.app.data.repository

import org.json.JSONObject
import vn.timmolietsi.app.data.local.SessionStore
import vn.timmolietsi.app.data.remote.HttpClient
import vn.timmolietsi.app.data.remote.mapObjects
import vn.timmolietsi.app.data.remote.toAdminUser
import vn.timmolietsi.app.data.remote.toAppConfig
import vn.timmolietsi.app.data.remote.toComment
import vn.timmolietsi.app.data.remote.toJson
import vn.timmolietsi.app.data.remote.toMatchReview
import vn.timmolietsi.app.data.remote.toMatchSummary
import vn.timmolietsi.app.data.remote.toMatchingRun
import vn.timmolietsi.app.data.remote.toModerationSummary
import vn.timmolietsi.app.data.remote.toMyMatch
import vn.timmolietsi.app.data.remote.toNotification
import vn.timmolietsi.app.data.remote.toPost
import vn.timmolietsi.app.data.remote.toRecord
import vn.timmolietsi.app.data.remote.toReport
import vn.timmolietsi.app.data.remote.toSearchPage
import vn.timmolietsi.app.data.remote.toUser
import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.MatchDecision
import vn.timmolietsi.app.domain.model.Page
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.Province
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.SearchQuery
import vn.timmolietsi.app.domain.model.UserAction
import vn.timmolietsi.app.domain.repository.AdminRepository
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.repository.ConfigRepository
import vn.timmolietsi.app.domain.repository.ListQuery
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.NotificationRepository
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.repository.SearchRepository

class AuthRepositoryImpl(private val http: HttpClient, private val session: SessionStore) : AuthRepository {
    override val isLoggedIn get() = session.token != null
    override var serverUrl: String
        get() = session.baseUrl
        set(v) { session.baseUrl = v }

    override suspend fun login(email: String, password: String) {
        val r = JSONObject(http.post("auth/login/", JSONObject().put("email", email).put("password", password)))
        session.token = r.getString("token")
    }

    override suspend fun register(email: String, password: String, displayName: String, role: ProviderRole, acceptTerms: Boolean) {
        val body = JSONObject().put("email", email).put("password", password).put("display_name", displayName)
            .put("role", role.code).put("accept_terms", acceptTerms)
        session.token = JSONObject(http.post("auth/register/", body)).getString("token")
    }

    override suspend fun logout() {
        runCatching { http.post("auth/logout/") }
        session.token = null
    }

    override suspend fun currentUser() = http.getJson("me/").toUser()

    override suspend fun updateProfile(displayName: String, phone: String, role: ProviderRole) =
        JSONObject(http.patch("me/", JSONObject().put("display_name", displayName).put("phone", phone).put("role", role.code))).toUser()

    override suspend fun deleteAccount() {
        http.delete("me/")
        session.token = null
    }
}

class PostRepositoryImpl(private val http: HttpClient) : PostRepository {
    override suspend fun myPosts() = http.getJson("posts/", mapOf("mine" to 1)).optJSONArray("results").mapObjects { it.toPost() }
    override suspend fun post(id: Long) = http.getJson("posts/$id/").toPost()
    override suspend fun create(draft: PostDraft) = JSONObject(http.post("posts/", draft.toJson(includeKind = true))).toPost()
    override suspend fun update(id: Long, draft: PostDraft) = JSONObject(http.patch("posts/$id/", draft.toJson(includeKind = false))).toPost()
    override suspend fun markResolved(id: Long) = JSONObject(http.patch("posts/$id/", JSONObject().put("status", "resolved"))).toPost()
    override suspend fun delete(id: Long) { http.delete("posts/$id/") }
    override suspend fun comments(postId: Long) =
        http.getJson("posts/$postId/comments/", mapOf("page_size" to 200)).optJSONArray("results").mapObjects { it.toComment() }

    override suspend fun addComment(postId: Long, body: String, parentId: Long?) =
        JSONObject(http.post("posts/$postId/comments/", JSONObject().put("body", body).apply { parentId?.let { put("parent", it) } })).toComment()

    override suspend fun reportPost(id: Long, reason: String) { http.post("posts/$id/report/", JSONObject().put("reason", reason)) }
    override suspend fun reportComment(id: Long, reason: String) { http.post("comments/$id/report/", JSONObject().put("reason", reason)) }
    override suspend fun blockUser(userId: Long) { http.post("users/$userId/block/") }
    override suspend fun uploadFile(postId: Long, bytes: ByteArray, mime: String, fileName: String) {
        http.upload("posts/$postId/files/", "file", bytes, mime, fileName)
    }

    override suspend fun removeFile(postId: Long, fileId: Long) {
        http.post("posts/$postId/files/remove/", JSONObject().put("file_id", fileId))
    }

    override suspend fun uploadImage(postId: Long, bytes: ByteArray, mime: String) =
        http.upload("posts/$postId/images/", "image", bytes, mime, "anh." + mime.substringAfter("/"))

    override suspend fun imageBytes(url: String) = http.bytes(url)
}

class SearchRepositoryImpl(private val http: HttpClient) : SearchRepository {
    override suspend fun search(query: SearchQuery, page: Int) = http.getJson(
        "search/", mapOf(
            "q" to query.text, "source" to query.source.code, "province" to query.province,
            "provider_role" to query.providerRole?.code, "page" to page,
        ),
    ).toSearchPage()

    override suspend fun record(id: Long) = http.getJson("records/$id/").toRecord()

    override suspend fun provinces(): List<Province> =
        http.getArray("provinces/").mapObjects { Province(it.getString("code"), it.getString("name")) }
}

class NotificationRepositoryImpl(private val http: HttpClient) : NotificationRepository {
    override suspend fun notifications() = http.getJson("notifications/").optJSONArray("results").mapObjects { it.toNotification() }
    override suspend fun unreadCount() = http.getJson("notifications/unread_count/").optInt("count")
    override suspend fun markRead(id: Long) { http.post("notifications/$id/read/") }
    override suspend fun markAllRead() { http.post("notifications/read_all/") }
    override suspend fun delete(id: Long) { http.delete("notifications/$id/") }
    override suspend fun clearRead() = JSONObject(http.post("notifications/clear_read/")).optInt("deleted")
    override suspend fun myMatches() = http.getJson("matches/").optJSONArray("results").mapObjects { it.toMyMatch() }
    override suspend fun consent(matchId: Long) = JSONObject(http.post("matches/$matchId/consent/")).toMyMatch()
}

class ModerationRepositoryImpl(private val http: HttpClient) : ModerationRepository {
    override suspend fun summary() = http.getJson("mod/summary/").toModerationSummary()

    private fun ListQuery.params() = mapOf("page" to page, "date_from" to dateFrom, "date_to" to dateTo)

    private fun <T> JSONObject.page(q: ListQuery, f: (JSONObject) -> T) =
        Page(optJSONArray("results").mapObjects(f), if (isNull("next")) null else q.page + 1, optInt("count"))

    override suspend fun pendingPosts(filter: String, q: ListQuery) =
        http.getJson("mod/posts/", mapOf("status" to filter) + q.params()).page(q) { it.toPost() }

    override suspend fun deletePost(id: Long, note: String) {
        http.post("mod/posts/$id/delete/", JSONObject().put("note", note))
    }

    override suspend fun reviewPost(id: Long, approve: Boolean, note: String) = JSONObject(
        http.post("mod/posts/$id/review/", JSONObject().put("action", if (approve) "approve" else "reject").put("note", note)),
    ).toPost()

    override suspend fun matches(status: String, kind: String?, q: ListQuery) =
        http.getJson("mod/matches/", mapOf("status" to status, "kind" to kind) + q.params()).page(q) { it.toMatchSummary() }

    override suspend fun matchReview(id: Long) = http.getJson("mod/matches/$id/").toMatchReview()

    override suspend fun decideMatch(id: Long, decision: MatchDecision, note: String) = JSONObject(
        http.post("mod/matches/$id/act/", JSONObject().put("action", decision.code).put("note", note)),
    ).toMatchReview()

    override suspend fun reports(q: ListQuery) = http.getJson("mod/reports/", q.params()).page(q) { it.toReport() }

    override suspend fun contactRequests(status: String, q: ListQuery) =
        http.getJson("mod/contact-requests/", mapOf("status" to status) + q.params()).page(q) { it.toModContactRequest() }

    override suspend fun actContact(id: Long, action: String, note: String, providerConsent: Boolean) = JSONObject(
        http.post("mod/contact-requests/$id/act/", JSONObject().put("action", action).put("note", note)
            .put("provider_consent", providerConsent)),
    ).toModContactRequest()

    override suspend fun resolveReport(id: Long, hide: Boolean) = JSONObject(
        http.post("mod/reports/$id/resolve/", JSONObject().put("action", if (hide) "hide" else "dismiss")),
    ).toReport()

    override suspend fun verifyRecord(id: Long, status: String, note: String) = JSONObject(
        http.post("records/$id/verify/", JSONObject().put("status", status).put("note", note)),
    ).toRecord()

    override suspend fun matchingStatus() = http.getJson("mod/matching/").toMatchingRun()
    override suspend fun runMatching(mode: String) =
        JSONObject(http.post("mod/matching/", JSONObject().put("mode", mode))).toMatchingRun()
    override suspend fun cancelMatching() =
        JSONObject(http.post("mod/matching/", JSONObject().put("action", "cancel"))).toMatchingRun()
}

class ConfigRepositoryImpl(private val http: HttpClient) : ConfigRepository {
    override suspend fun appConfig() = http.getJson("app-config/").toAppConfig()
}

class AdminRepositoryImpl(private val http: HttpClient) : AdminRepository {
    override suspend fun users(query: String, filter: String): List<AdminUser> =
        http.getJson("admin/users/", mapOf("q" to query, "filter" to filter)).optJSONArray("results").mapObjects { it.toAdminUser() }

    override suspend fun act(userId: Long, action: UserAction, reason: String) = JSONObject(
        http.post("admin/users/$userId/act/", JSONObject().put("action", action.code).put("reason", reason)),
    ).toAdminUser()
}
