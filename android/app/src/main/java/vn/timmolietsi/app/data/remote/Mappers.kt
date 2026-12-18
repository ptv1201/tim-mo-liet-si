package vn.timmolietsi.app.data.remote

import org.json.JSONArray
import org.json.JSONObject
import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.PostAttachment
import vn.timmolietsi.app.domain.model.AppConfig
import vn.timmolietsi.app.domain.model.AppNotification
import vn.timmolietsi.app.domain.model.Author
import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.CompareRow
import vn.timmolietsi.app.domain.model.GraveInfo
import vn.timmolietsi.app.domain.model.MartyrInfo
import vn.timmolietsi.app.domain.model.MartyrRecord
import vn.timmolietsi.app.domain.model.MatchKind
import vn.timmolietsi.app.domain.model.MatchReview
import vn.timmolietsi.app.domain.model.MatchSide
import vn.timmolietsi.app.domain.model.MatchSummary
import vn.timmolietsi.app.domain.model.MatchingRun
import vn.timmolietsi.app.domain.model.ModerationSummary
import vn.timmolietsi.app.domain.model.MyMatch
import vn.timmolietsi.app.domain.model.OtherSource
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.ReportItem
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.domain.model.SearchItem
import vn.timmolietsi.app.domain.model.SearchPage
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.model.User

/* Chuyển JSON của API <-> model domain. Mọi chi tiết định dạng API chỉ nằm ở đây. */

internal fun JSONObject.str(k: String): String = if (!has(k) || isNull(k)) "" else opt(k).toString()
internal fun JSONObject.intOrNull(k: String): Int? = if (!has(k) || isNull(k)) null else optInt(k)
internal fun JSONObject.longOrNull(k: String): Long? = if (!has(k) || isNull(k)) null else optLong(k)
internal fun <T> JSONArray?.mapObjects(f: (JSONObject) -> T): List<T> =
    if (this == null) emptyList() else (0 until length()).map { f(getJSONObject(it)) }

private fun JSONObject?.toStringMap(): Map<String, String> {
    if (this == null) return emptyMap()
    return keys().asSequence().associateWith { str(it) }.filterValues { it.isNotBlank() }
}

private fun date(s: String) = s.take(16).replace("T", " ")

fun JSONObject.toUser() = User(
    email = str("email"), displayName = str("display_name"), phone = str("phone"),
    role = ProviderRole.of(str("role")) ?: ProviderRole.OTHER, systemRole = SystemRole.of(str("system_role")),
)

private fun JSONObject?.toAuthor(): Author =
    Author(this?.optLong("id") ?: 0, this?.optString("display_name")?.ifBlank { null } ?: "Ẩn danh",
        ProviderRole.of(this?.optString("role")))

fun JSONObject.toPost() = Post(
    id = getLong("id"),
    kind = PostKind.of(str("kind")),
    status = str("status"),
    reviewStatus = ReviewStatus.of(str("review_status")),
    reviewNote = str("review_note"),
    title = str("title"),
    body = str("body"),
    author = optJSONObject("author").toAuthor(),
    posterRole = ProviderRole.of(str("poster_role")),
    isOwner = optBoolean("is_owner"),
    martyr = MartyrInfo(
        name = str("martyr_name"), aliases = str("aliases"), birthYear = intOrNull("birth_year"),
        commune = str("hometown_commune"), district = str("hometown_district"), province = str("hometown_province"),
        fatherName = str("father_name"), motherName = str("mother_name"), unit = str("unit"), rank = str("rank"),
        position = str("position"), enlistDate = str("enlist_date"), enlistYear = intOrNull("enlist_year"),
        deathYear = intOrNull("death_year"), deathDate = str("death_date"), deathPlace = str("death_place"),
        deathReason = str("death_reason"), knownBurial = str("known_burial"),
    ),
    grave = GraveInfo(str("cemetery"), str("grave_location"), str("inscription")),
    relics = str("relics"),
    burialStory = str("burial_story"),
    scamFlag = optBoolean("scam_flag"),
    commentCount = optInt("comment_count"),
    images = optJSONArray("images").mapObjects { it.str("image") },
    createdAt = str("created_at").take(10),
    privateContact = listOf(str("contact_info"), str("author_email"), str("author_phone"))
        .filter { it.isNotBlank() }.joinToString(" · "),
    scamKeywords = str("scam_keywords"),
    externalSource = str("external_source"),
    externalUrl = str("external_url"),
    reviewedAt = str("reviewed_at").take(16).replace("T", " "),
    files = optJSONArray("files").mapObjects {
        PostAttachment(
            id = it.getLong("id"), name = it.str("original_name").ifBlank { it.str("url").substringAfterLast("/") },
            fileUrl = it.str("file"), sourceUrl = it.str("url"), size = it.optInt("size"), status = it.str("status"),
            statusLabel = it.str("status_label"), note = it.str("note"), importedRecords = it.optInt("imported_records"),
        )
    },
)

fun PostDraft.toJson(includeKind: Boolean): JSONObject {
    fun yr(v: Int?): Any = v ?: JSONObject.NULL
    return JSONObject().apply {
        if (includeKind) put("kind", kind.code)
        put("poster_role", posterRole.code)
        put("title", title); put("body", body)
        put("martyr_name", martyr.name); put("aliases", martyr.aliases)
        put("birth_year", yr(martyr.birthYear))
        put("hometown_commune", martyr.commune); put("hometown_district", martyr.district)
        put("hometown_province", martyr.province)
        put("father_name", martyr.fatherName); put("mother_name", martyr.motherName)
        put("unit", martyr.unit); put("rank", martyr.rank); put("position", martyr.position)
        put("enlist_date", martyr.enlistDate); put("enlist_year", yr(martyr.enlistYear))
        put("death_year", yr(martyr.deathYear)); put("death_date", martyr.deathDate)
        put("death_place", martyr.deathPlace); put("death_reason", martyr.deathReason)
        put("known_burial", martyr.knownBurial)
        put("cemetery", grave.cemetery); put("grave_location", grave.location); put("inscription", grave.inscription)
        put("relics", relics); put("burial_story", burialStory); put("contact_info", contactInfo)
    }
}

fun JSONObject.toRecord() = MartyrRecord(
    id = getLong("id"), fullName = str("full_name"), hometown = str("hometown"), rank = str("rank"),
    position = str("position"), enlistDate = str("enlist_date"), deathDate = str("death_date"),
    deathReason = str("death_reason"), deathPlace = str("death_place"), cemetery = str("cemetery"),
    graveLocation = str("grave_location"), relics = str("relics"), burialStory = str("burial_story"),
    fatherName = str("father_name"), motherName = str("mother_name"), relatives = str("relatives"),
    source = str("source"), sourceUrl = str("source_url"), isOfficial = str("source_kind") == "official",
    sourceKindLabel = str("source_kind_label"), reportingOrg = str("reporting_org"),
    providerName = str("provider_name"), providerRoleLabel = str("provider_role_label"),
    providerDetail = str("provider_detail"), verification = str("verification"),
    verificationLabel = str("verification_label"), verificationNote = str("verification_note"), collectedAt = str("collected_at").take(10),
    original = optJSONObject("original").toStringMap(),
    providerPhone = str("provider_phone"), providerAddress = str("provider_address"),
    contactMode = str("contact_mode").ifBlank { "none" }, nextSteps = optJSONArray("next_steps").strList(),
    otherSources = optJSONArray("other_sources").let { arr ->
        if (arr == null) emptyList() else (0 until arr.length()).map { i ->
            val o = arr.getJSONObject(i)
            OtherSource(
                id = o.getLong("id"), source = o.str("source"), sourceKindLabel = o.str("source_kind_label"),
                fullName = o.str("full_name"),
                birthYear = if (o.isNull("birth_year")) null else o.optInt("birth_year"),
                deathYear = if (o.isNull("death_year")) null else o.optInt("death_year"),
                hometown = o.str("hometown"), cemetery = o.str("cemetery"),
                graveLocation = o.str("grave_location"), sourceUrl = o.str("source_url"),
            )
        }
    },
    filledFrom = optJSONObject("filled_from").toStringMap(),
)

internal fun JSONArray?.strList(): List<String> =
    if (this == null) emptyList() else (0 until length()).map { optString(it) }.filter { it.isNotBlank() }

fun JSONObject.toSearchPage(): SearchPage = SearchPage(
    items = optJSONArray("results").mapObjects { r ->
        if (r.str("type") == "record") SearchItem.RecordItem(r.getJSONObject("record").toRecord())
        else SearchItem.PostItem(r.getJSONObject("post").toPost())
    },
    nextPage = intOrNull("next"),
    countPosts = optInt("count_posts"),
    countRecords = optInt("count_records"),
)

fun JSONObject.toComment(): Comment = Comment(
    getLong("id"), longOrNull("parent"), optJSONObject("author").toAuthor(), str("body"),
    optBoolean("scam_flag"), date(str("created_at")),
)

fun JSONObject.toNotification(): AppNotification {
    val d = optJSONObject("data") ?: JSONObject()
    return AppNotification(
        getLong("id"), str("kind"), str("title"), str("body"), optBoolean("is_read"),
        d.longOrNull("post_id"), d.longOrNull("match_id"), d.optBoolean("review"), date(str("created_at")),
        d.longOrNull("contact_request_id"), d.optString("mod_tab"),
    )
}

fun JSONObject.toMyMatch(): MyMatch {
    val mine = optJSONObject("my_post")
    val other = optJSONObject("other") ?: JSONObject()
    return MyMatch(
        id = getLong("id"), reason = str("llm_reason"), myPostTitle = mine?.str("title") ?: "",
        otherTitle = other.str("title"), otherName = other.str("martyr_name"), otherCemetery = other.str("cemetery"),
        otherGrave = other.str("grave_location"), otherSource = other.str("source"),
        otherPostId = if (other.str("type") == "post") other.longOrNull("id") else null,
        myConsent = optBoolean("my_consent"), contactShared = !isNull("contact_shared_at"),
        otherContactMode = str("other_contact_mode").ifBlank { "owner" }, nextSteps = optJSONArray("next_steps").strList(),
        otherUrl = other.str("url"),
    )
}

fun JSONObject.toModerationSummary() = ModerationSummary(
    optInt("pending_posts"), optInt("pending_matches"), optInt("approved_unsent"), optInt("contact_requests"),
    optInt("open_reports"), optInt("flagged_posts"), optInt("unverified_records"), optInt("contact_requests_waiting"),
)

fun JSONObject.toAppConfig(): AppConfig {
    val tips = optJSONArray("post_tips")
    return AppConfig(
        minVersionCode = optInt("min_version_code", 1), latestVersionCode = optInt("latest_version_code", 1),
        updateUrl = str("update_url"), announcement = str("announcement"),
        postTips = if (tips == null) emptyList() else (0 until tips.length()).map { tips.getString(it) },
    )
}

fun JSONObject.toMatchingRun(): MatchingRun {
    val stats = optJSONObject("stats")
    val pending = optJSONObject("pending")
    return MatchingRun(
        state = str("state").ifBlank { "idle" }, modeLabel = str("mode_label"), by = str("by"),
        startedAt = str("started_display"), finishedAt = str("finished_display"),
        newSuggestions = stats?.optInt("pending") ?: 0, error = str("error"),
        pendingTotal = pending?.optInt("total") ?: 0,
        progress = str("progress"), cancelRequested = optBoolean("cancel_requested"),
    )
}

fun JSONObject.toMatchSummary() = MatchSummary(
    id = getLong("id"), score = optDouble("score"), status = str("status"), kind = MatchKind.of(str("kind")),
    aTitle = str("a_title"), bTitle = str("b_title"), llmReason = str("llm_reason"),
    verified = !isNull("verified_at") && has("verified_at"), verifyNote = str("verify_note"),
)

private fun JSONObject.toSide() = MatchSide(
    type = str("type"), id = optLong("id"), label = str("label"), title = str("title"), body = str("body"),
    author = str("author"), providerRole = str("provider_role"), extra = optJSONObject("extra").toStringMap(),
    contact = optJSONObject("contact").toStringMap(), sourceUrl = str("source_url"), scam = optBoolean("scam"),
)

fun JSONObject.toMatchReview() = MatchReview(
    summary = toMatchSummary(),
    a = getJSONObject("a").toSide(),
    b = getJSONObject("b").toSide(),
    rows = optJSONArray("rows").mapObjects {
        CompareRow(
            it.str("label"), it.optInt("weight"), if (it.isNull("sim")) null else it.optDouble("sim"),
            it.str("a"), it.str("b"), it.str("a_norm"), it.str("b_norm"),
        )
    },
    reviewNote = str("review_note"), consentA = optBoolean("consent_a"), consentB = optBoolean("consent_b"),
    contactShared = !isNull("contact_shared_at"),
)

fun JSONObject.toReport(): ReportItem {
    val t = optJSONObject("target") ?: JSONObject()
    return ReportItem(
        getLong("id"), str("status"), str("reason"), str("reporter_name"), t.str("type"), t.optLong("id"),
        t.longOrNull("post_id"), t.str("text"), t.optBoolean("hidden"),
    )
}

fun JSONObject.toAdminUser() = AdminUser(
    id = getLong("id"), email = str("email"), displayName = str("display_name"), role = ProviderRole.of(str("role")),
    systemRole = SystemRole.of(str("system_role")), isActive = optBoolean("is_active", true),
    postCount = optInt("post_count"), reportCount = optInt("report_count"),
)
