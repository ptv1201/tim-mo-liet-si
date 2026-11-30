package vn.timmolietsi.app.domain.model

/** Kết quả máy đọc một đoạn văn bản tự do (đăng bài một ô) – CHƯA lưu. */
data class QuickPostPreview(
    val kind: PostKind,
    val title: String,
    /** Các trường máy trích được, khóa theo tên trường API (martyr_name, birth_year…). */
    val fields: Map<String, String>,
    val found: List<String>,
    val missing: List<String>,
    val warnings: List<String>,
)

enum class ContactTargetType { POST, RECORD }

/** Đối tượng muốn liên hệ: một bài đăng hoặc một bản ghi nguồn tìm thấy trong kết quả tìm kiếm. */
data class ContactTarget(val type: ContactTargetType, val id: Long, val title: String)

/** Yêu cầu liên hệ. Chỉ có liên hệ của bên kia (sharedContact) SAU KHI kiểm duyệt đã chuyển. */
data class ContactRequest(
    val id: Long,
    val status: String,
    val statusLabel: String,
    val message: String,
    val target: ContactTarget,
    val requesterName: String,
    /** "sent" = tôi gửi đi; "received" = người khác gửi về bài của tôi. */
    val direction: String,
    val modNote: String,
    val createdAt: String,
    /** "contact" = kết nối liên hệ; "verify" = nhờ kiểm duyệt hỗ trợ xác minh (bản ghi không có người cung cấp). */
    val kind: String = "contact",
    val kindLabel: String = "",
    /** Liên hệ của bên kia, có khi kiểm duyệt đã chuyển (hai bên đồng ý) */
    val sharedContact: String = "",
) {
    val canRespond get() = direction == "received" && status == "waiting_owner"
}

/** Một bên trong yêu cầu liên hệ, phía kiểm duyệt (thấy liên hệ riêng tư để chuyển). */
data class ContactParty(val name: String, val lines: List<String>)

/** Yêu cầu liên hệ, phía kiểm duyệt viên. */
data class ModContactRequest(
    val id: Long,
    /** "contact" | "verify" */
    val kind: String,
    val status: String,
    val statusLabel: String,
    val message: String,
    val requester: ContactParty,
    val targetType: ContactTargetType,
    val targetId: Long,
    val targetTitle: String,
    val targetUrl: String,
    /** Người đăng bài / người cung cấp bản ghi */
    val owner: ContactParty,
    /** Người cung cấp không có tài khoản: phải gọi hỏi và được đồng ý trước khi chuyển */
    val needsProviderConsent: Boolean,
    /** Bài nhập từ Facebook: ghi chú phải ghi cách liên hệ đã thống nhất với người đăng */
    val isExternalPost: Boolean,
    val ownerAccepted: Boolean,
    val modNote: String,
    val createdAt: String,
)
