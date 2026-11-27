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

/** Yêu cầu liên hệ. Không bao giờ chứa số điện thoại/email của bên kia: người kiểm duyệt chuyển giúp. */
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
) {
    val canRespond get() = direction == "received" && status == "waiting_owner"
}
