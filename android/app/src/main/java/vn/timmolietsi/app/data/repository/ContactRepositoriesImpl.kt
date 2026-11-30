package vn.timmolietsi.app.data.repository

import org.json.JSONObject
import vn.timmolietsi.app.data.remote.HttpClient
import vn.timmolietsi.app.data.remote.mapObjects
import vn.timmolietsi.app.data.remote.toPost
import vn.timmolietsi.app.domain.model.ContactParty
import vn.timmolietsi.app.domain.model.ContactRequest
import vn.timmolietsi.app.domain.model.ContactTarget
import vn.timmolietsi.app.domain.model.ModContactRequest
import vn.timmolietsi.app.domain.model.ContactTargetType
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.QuickPostPreview
import vn.timmolietsi.app.domain.repository.ContactRepository
import vn.timmolietsi.app.domain.repository.QuickPostRepository

class QuickPostRepositoryImpl(private val http: HttpClient) : QuickPostRepository {
    override suspend fun parse(text: String, kind: PostKind?): QuickPostPreview {
        val body = JSONObject().put("text", text).apply { kind?.let { put("kind", it.code) } }
        val r = JSONObject(http.post("posts/parse/", body))
        val f = r.optJSONObject("fields") ?: JSONObject()
        val fields = f.keys().asSequence().filter { !f.isNull(it) && it != "body" }
            .associateWith { f.opt(it)?.toString().orEmpty() }.filterValues { it.isNotBlank() }
        return QuickPostPreview(
            kind = PostKind.of(f.optString("kind")), title = f.optString("title"), fields = fields,
            found = r.optJSONArray("found").strings(), missing = r.optJSONArray("missing").strings(),
            warnings = r.optJSONArray("warnings").strings(),
        )
    }

    override suspend fun create(text: String, kind: PostKind, contactInfo: String, fields: Map<String, String>) =
        JSONObject(http.post("posts/quick/", JSONObject().put("text", text).put("kind", kind.code)
            .put("contact_info", contactInfo).put("fields", JSONObject(fields.minus("kind"))))).toPost()
}

class ContactRepositoryImpl(private val http: HttpClient) : ContactRepository {
    override suspend fun send(target: ContactTarget, message: String, myContact: String, kind: String): ContactRequest {
        val key = if (target.type == ContactTargetType.POST) "post_id" else "record_id"
        return JSONObject(http.post("contact-requests/", JSONObject().put(key, target.id)
            .put("message", message).put("my_contact", myContact).put("kind", kind))).toContactRequest()
    }

    override suspend fun list(box: String?) =
        http.getJson("contact-requests/", mapOf("box" to box)).optJSONArray("results").mapObjects { it.toContactRequest() }

    override suspend fun respond(id: Long, accept: Boolean) =
        JSONObject(http.post("contact-requests/$id/respond/", JSONObject().put("accept", accept))).toContactRequest()
}

private fun org.json.JSONArray?.strings(): List<String> =
    if (this == null) emptyList() else (0 until length()).map { optString(it) }.filter { it.isNotBlank() }

internal fun JSONObject.toContactRequest(): ContactRequest {
    val t = optJSONObject("target") ?: JSONObject()
    return ContactRequest(
        id = getLong("id"), status = optString("status"), statusLabel = optString("status_label"),
        message = optString("message"),
        target = ContactTarget(
            if (t.optString("type") == "record") ContactTargetType.RECORD else ContactTargetType.POST,
            t.optLong("id"), t.optString("title"),
        ),
        requesterName = optString("requester_name"), direction = optString("direction"),
        modNote = if (isNull("mod_note")) "" else optString("mod_note"),
        createdAt = optString("created_at").take(16).replace("T", " "),
        kind = optString("kind").ifBlank { "contact" }, kindLabel = optString("kind_label"),
        sharedContact = if (isNull("shared_contact")) "" else optString("shared_contact"),
    )
}

internal fun JSONObject.toModContactRequest(): ModContactRequest {
    fun s(o: JSONObject?, k: String) = if (o == null || !o.has(k) || o.isNull(k)) "" else o.optString(k)
    val req = optJSONObject("requester")
    val t = optJSONObject("target") ?: JSONObject()
    val owner = t.optJSONObject("owner")
    val isRecord = t.optString("type") == "record"
    val ownerLines = listOf("Liên hệ ghi trong bài" to s(owner, "contact"), "SĐT" to s(owner, "phone"),
        "Email" to s(owner, "email"), "Địa chỉ" to s(owner, "address"))
        .filter { it.second.isNotBlank() }.map { "${it.first}: ${it.second}" }
    val reqLines = listOf("Liên hệ đã để lại" to s(req, "contact"), "SĐT" to s(req, "phone"), "Email" to s(req, "email"))
        .filter { it.second.isNotBlank() }.map { "${it.first}: ${it.second}" }
    return ModContactRequest(
        id = getLong("id"), kind = optString("kind").ifBlank { "contact" }, status = optString("status"),
        statusLabel = optString("status_label"), message = optString("message"),
        requester = ContactParty(s(req, "name").ifBlank { "Người tìm" }, reqLines),
        targetType = if (isRecord) ContactTargetType.RECORD else ContactTargetType.POST,
        targetId = t.optLong("id"), targetTitle = t.optString("title"),
        targetUrl = s(t, "external_url").ifBlank { s(t, "source_url") },
        owner = ContactParty(s(owner, "name").ifBlank { if (isRecord) s(t, "source") else "Người đăng" }, ownerLines),
        needsProviderConsent = optBoolean("needs_provider_consent"),
        isExternalPost = !isRecord && t.optBoolean("external"),
        ownerAccepted = !isNull("owner_responded_at"),
        modNote = if (isNull("mod_note")) "" else optString("mod_note"),
        createdAt = optString("created_at").take(16).replace("T", " "),
    )
}
