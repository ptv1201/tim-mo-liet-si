package vn.timmolietsi.app.domain.model

/** Vai trò người dùng / người cung cấp thông tin (theo phân tích nghiệp vụ). */
enum class ProviderRole(val code: String, val label: String) {
    RELATIVE("relative", "Thân nhân liệt sĩ"),
    VETERAN("veteran", "Cựu chiến binh"),
    WITNESS("witness", "Nhân chứng"),
    CARETAKER("caretaker", "Người quản lý nghĩa trang/khu mộ"),
    VOLUNTEER("volunteer", "Tình nguyện viên"),
    OTHER("other", "Khác");

    companion object {
        fun of(code: String?): ProviderRole? = entries.firstOrNull { it.code == code }
    }
}

/** Quyền trong hệ thống: người dùng, kiểm duyệt viên, quản trị viên. */
enum class SystemRole(val code: String, val label: String) {
    USER("user", "Người dùng"),
    MODERATOR("moderator", "Kiểm duyệt viên"),
    ADMIN("admin", "Quản trị viên");

    val canModerate get() = this != USER
    val canAdminister get() = this == ADMIN

    companion object {
        fun of(code: String?) = entries.firstOrNull { it.code == code } ?: USER
    }
}

enum class PostKind(val code: String, val label: String) {
    SEEKING("seeking", "Thân nhân tìm mộ"),
    PROVIDING("providing", "Cung cấp thông tin mộ");

    companion object {
        fun of(code: String?) = entries.firstOrNull { it.code == code } ?: SEEKING
    }
}

enum class ReviewStatus(val code: String, val label: String) {
    PENDING("pending", "Chờ kiểm duyệt"),
    APPROVED("approved", "Đã duyệt"),
    REJECTED("rejected", "Cần chỉnh sửa");

    companion object {
        fun of(code: String?) = entries.firstOrNull { it.code == code } ?: PENDING
    }
}

/** Nguồn dữ liệu khi tìm kiếm: cả hai, chính thống (cơ quan nhà nước), người dùng cung cấp. */
enum class SourceFilter(val code: String, val label: String) {
    ALL("all", "Tất cả"),
    OFFICIAL("official", "Chính thống"),
    COMMUNITY("community", "Cộng đồng"),
}

data class User(
    val email: String,
    val displayName: String,
    val phone: String,
    val role: ProviderRole,
    val systemRole: SystemRole,
)

data class Author(val id: Long, val name: String, val role: ProviderRole?)

data class Province(val code: String, val name: String)

data class Page<T>(val items: List<T>, val nextPage: Int?, val total: Int = items.size)

data class Post(
    val id: Long,
    val kind: PostKind,
    val status: String,
    val reviewStatus: ReviewStatus,
    val reviewNote: String,
    val title: String,
    val body: String,
    val author: Author,
    val posterRole: ProviderRole?,
    val isOwner: Boolean,
    val martyr: MartyrInfo,
    val grave: GraveInfo,
    val relics: String,
    val burialStory: String,
    val scamFlag: Boolean,
    val commentCount: Int,
    val images: List<String>,
    val createdAt: String,
    /** Chỉ có khi kiểm duyệt viên xem */
    val privateContact: String = "",
    val scamKeywords: String = "",
    /** Bài nhập từ nguồn ngoài (VD nhóm Facebook) */
    val externalSource: String = "",
    val externalUrl: String = "",
    /** Lúc kiểm duyệt duyệt / trả về bài (người đăng nhận thông báo ngay lúc đó) */
    val reviewedAt: String = "",
    /** File đính kèm (người đăng tải lên, hoặc tải từ link chia sẻ trong bài) */
    val files: List<PostAttachment> = emptyList(),
) {
    val statusLabel get() = when (status) { "resolved" -> "Đã tìm thấy"; "hidden" -> "Đã ẩn"; else -> "Đang mở" }
}

data class MartyrInfo(
    val name: String = "",
    val aliases: String = "",
    val birthYear: Int? = null,
    val commune: String = "",
    val district: String = "",
    val province: String = "",
    val fatherName: String = "",
    val motherName: String = "",
    val unit: String = "",
    val rank: String = "",
    val position: String = "",
    val enlistDate: String = "",
    val enlistYear: Int? = null,
    val deathYear: Int? = null,
    val deathDate: String = "",
    val deathPlace: String = "",
    val deathReason: String = "",
    val knownBurial: String = "",
) {
    val hometown get() = listOf(commune, district, province).filter { it.isNotBlank() }.joinToString(", ")
}

data class GraveInfo(val cemetery: String = "", val location: String = "", val inscription: String = "")

/** Dữ liệu người dùng nhập khi đăng/sửa bài. */
data class PostDraft(
    val kind: PostKind = PostKind.SEEKING,
    val posterRole: ProviderRole = ProviderRole.RELATIVE,
    val title: String = "",
    val body: String = "",
    val martyr: MartyrInfo = MartyrInfo(),
    val grave: GraveInfo = GraveInfo(),
    val relics: String = "",
    val burialStory: String = "",
    val contactInfo: String = "",
)

/** Bản ghi liệt sĩ từ nguồn bên ngoài, kèm nguồn gốc của dữ kiện. */
data class MartyrRecord(
    val id: Long,
    val fullName: String,
    val hometown: String,
    val rank: String,
    val position: String,
    val enlistDate: String,
    val deathDate: String,
    val deathReason: String,
    val deathPlace: String,
    val cemetery: String,
    val graveLocation: String,
    val relics: String,
    val burialStory: String,
    val fatherName: String = "",
    val motherName: String = "",
    val relatives: String = "",
    val source: String,
    val sourceUrl: String,
    val isOfficial: Boolean,
    val sourceKindLabel: String,
    val reportingOrg: String,
    val providerName: String,
    val providerRoleLabel: String,
    val providerDetail: String,
    val verification: String,
    val verificationLabel: String,
    val verificationNote: String = "",
    val collectedAt: String,
    val original: Map<String, String>,
    /** Chỉ có khi kiểm duyệt viên xem */
    val providerPhone: String = "",
    val providerAddress: String = "",
    /** "provider" = có người cung cấp để kiểm duyệt hỏi; "none" = chỉ có thông tin mộ (luật D11). */
    val contactMode: String = "none",
    val nextSteps: List<String> = emptyList(),
    /** Các nguồn khác cùng ghi nhận liệt sĩ này (bản ghi trùng đã gộp hồ sơ, luật D15). */
    val otherSources: List<OtherSource> = emptyList(),
    /** Trường được điền từ nguồn khác cùng hồ sơ (bản ghi tổng hợp): tên trường API -> tên nguồn. */
    val filledFrom: Map<String, String> = emptyMap(),
)

/** Một nguồn khác cùng ghi nhận liệt sĩ (bản ghi trùng đã gộp vào cùng hồ sơ). */
data class OtherSource(
    val id: Long,
    val source: String,
    val sourceKindLabel: String,
    val fullName: String,
    val birthYear: Int?,
    val deathYear: Int?,
    val hometown: String,
    val cemetery: String,
    val graveLocation: String,
    val sourceUrl: String,
)

sealed interface SearchItem {
    data class PostItem(val post: Post) : SearchItem
    data class RecordItem(val record: MartyrRecord) : SearchItem
}

data class SearchQuery(
    val text: String = "",
    val source: SourceFilter = SourceFilter.ALL,
    val province: String = "",
    val providerRole: ProviderRole? = null,
)

data class SearchPage(val items: List<SearchItem>, val nextPage: Int?, val countPosts: Int, val countRecords: Int)

data class Comment(val id: Long, val parentId: Long?, val author: Author, val body: String, val scamFlag: Boolean, val createdAt: String)

data class AppNotification(
    val id: Long, val kind: String, val title: String, val body: String, val isRead: Boolean,
    val postId: Long?, val matchId: Long?, val forReview: Boolean, val createdAt: String,
    val contactRequestId: Long? = null,
    /** Thông báo việc cho kiểm duyệt: mở thẳng tab này của màn Kiểm duyệt (VD "contacts") */
    val modTab: String = "",
)

/** Kết quả khớp đã gửi cho người dùng (không có liên hệ của bên kia). */
data class MyMatch(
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
    /** owner | external | provider | none: "none" = bên kia là dữ liệu mộ, không có ai để kết nối. */
    val otherContactMode: String = "owner",
    val nextSteps: List<String> = emptyList(),
    /** Bên kia là dữ liệu sưu tầm: link bài/trang gốc để tự liên hệ (luật D11) */
    val otherUrl: String = "",
)

// ---------------- Kiểm duyệt & quản trị ----------------

data class ModerationSummary(
    val pendingPosts: Int = 0,
    val pendingMatches: Int = 0,
    val approvedUnsent: Int = 0,
    val contactRequests: Int = 0,
    val openReports: Int = 0,
    val flaggedPosts: Int = 0,
    val unverifiedRecords: Int = 0,
    /** Yêu cầu liên hệ từ tìm kiếm đang chờ kiểm duyệt chuyển */
    val contactWaiting: Int = 0,
)

/** Cấu hình do máy chủ quyết định: đổi được sau khi phát hành mà không cần ra bản app mới. */
data class AppConfig(
    val minVersionCode: Int = 1,
    val latestVersionCode: Int = 1,
    val updateUrl: String = "",
    val announcement: String = "",
    val postTips: List<String> = emptyList(),
)

/** Trạng thái lượt quét so khớp do quản trị viên bấm. */
data class MatchingRun(
    val state: String = "idle",          // idle | running | done | failed | cancelled
    val modeLabel: String = "",
    val by: String = "",
    val startedAt: String = "",
    val finishedAt: String = "",
    val newSuggestions: Int = 0,
    val error: String = "",
    val pendingTotal: Int = 0,
    val progress: String = "",
    val cancelRequested: Boolean = false,
) {
    val isRunning get() = state == "running"
}

enum class MatchKind(val code: String, val label: String, val hint: String) {
    SEEKING_FOUND("seeking_found", "Tìm mộ ↔ thông tin mộ",
        "Bài tìm mộ có thể khớp thông tin mộ. Duyệt & gửi để báo cho thân nhân."),
    DUPLICATE_RECORDS("duplicate_records", "Nghi trùng bản ghi",
        "Hai bản ghi nguồn có thể là cùng một liệt sĩ. Duyệt = xác nhận trùng và gộp hồ sơ, không gửi thông báo."),
    RELATED("related", "Có thể liên quan", "Hai nguồn có thể nói về cùng một liệt sĩ.");

    companion object {
        fun of(code: String?) = entries.firstOrNull { it.code == code } ?: RELATED
    }
}

data class MatchSummary(
    val id: Long, val score: Double, val status: String, val kind: MatchKind,
    val aTitle: String, val bTitle: String, val llmReason: String,
    /** Đã xác minh có căn cứ -> hai bên đã gộp vào một hồ sơ (luật D14) */
    val verified: Boolean = false, val verifyNote: String = "",
)

data class MatchSide(
    val type: String,
    val id: Long,
    val label: String,
    val title: String,
    val body: String,
    val author: String,
    val providerRole: String,
    val extra: Map<String, String>,
    val contact: Map<String, String>,
    val sourceUrl: String,
    val scam: Boolean,
)

data class CompareRow(
    val label: String, val weight: Int, val similarity: Double?,
    val a: String, val b: String, val aNormalized: String, val bNormalized: String,
)

data class MatchReview(
    val summary: MatchSummary,
    val a: MatchSide,
    val b: MatchSide,
    val rows: List<CompareRow>,
    val reviewNote: String,
    val consentA: Boolean,
    val consentB: Boolean,
    val contactShared: Boolean,
)

enum class MatchDecision(val code: String) {
    APPROVE("approve"), APPROVE_AND_NOTIFY("approve_notify"), NOTIFY("notify"),
    REJECT("reject"), CONTACT_SHARED("contact_shared"),
    /** Đã xác minh có căn cứ -> gộp hồ sơ */
    VERIFY("verify"),
}

data class ReportItem(
    val id: Long, val status: String, val reason: String, val reporterName: String,
    val targetType: String, val targetId: Long, val postId: Long?, val text: String, val hidden: Boolean,
)

data class AdminUser(
    val id: Long, val email: String, val displayName: String, val role: ProviderRole?,
    val systemRole: SystemRole, val isActive: Boolean, val postCount: Int, val reportCount: Int,
)

enum class UserAction(val code: String, val label: String) {
    MAKE_MODERATOR("make_moderator", "Cấp quyền kiểm duyệt"),
    REMOVE_MODERATOR("remove_moderator", "Thu quyền kiểm duyệt"),
    LOCK("lock", "Khóa tài khoản"),
    UNLOCK("unlock", "Mở khóa"),
}

/** File đính kèm bài đăng. status: pending | imported | not_useful | stored | error. */
data class PostAttachment(
    val id: Long, val name: String, val fileUrl: String, val sourceUrl: String, val size: Int,
    val status: String, val statusLabel: String, val note: String, val importedRecords: Int,
)

/** Ảnh / file người đăng chọn trong form, chưa tải lên (tải sau khi bài được lưu). */
data class PendingAttachment(val name: String, val mime: String, val bytes: ByteArray, val isImage: Boolean) {
    val sizeLabel get() = if (bytes.size >= 1_048_576) "%.1f MB".format(bytes.size / 1_048_576f) else "${bytes.size / 1024 + 1} KB"
    override fun equals(other: Any?) = other is PendingAttachment && other.name == name && other.bytes.contentEquals(bytes)
    override fun hashCode() = name.hashCode() * 31 + bytes.contentHashCode()
}
