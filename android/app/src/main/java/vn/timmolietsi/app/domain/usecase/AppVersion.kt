package vn.timmolietsi.app.domain.usecase

import vn.timmolietsi.app.domain.model.AppConfig

enum class UpdateNeed { NONE, OPTIONAL, REQUIRED }

/** Quyết định có cần cập nhật app không, dựa vào cấu hình máy chủ (không phụ thuộc Android). */
class CheckAppVersionUseCase {
    operator fun invoke(currentVersionCode: Int, config: AppConfig): UpdateNeed = when {
        currentVersionCode < config.minVersionCode -> UpdateNeed.REQUIRED
        currentVersionCode < config.latestVersionCode -> UpdateNeed.OPTIONAL
        else -> UpdateNeed.NONE
    }
}

/** Lời khuyên dùng khi chưa tải được cấu hình từ máy chủ (VD mất mạng). */
val DEFAULT_POST_TIPS = listOf(
    "Điền vào các ô có sẵn thay vì gom hết vào phần mô tả: mỗi ô một thông tin giúp hệ thống so khớp nhanh và chính xác.",
    "Ghi họ tên đầy đủ, có dấu; năm ghi đủ 4 chữ số; quê ghi xã – huyện – tỉnh (tên tỉnh cũ vẫn dùng được).",
    "Có giấy báo tử? Hãy chép lại các dòng chữ quan trọng thay vì chỉ chụp ảnh.",
)
