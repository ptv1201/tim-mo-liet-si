package vn.timmolietsi.app.domain.usecase

import vn.timmolietsi.app.domain.ValidationException
import vn.timmolietsi.app.domain.model.ContactRequest
import vn.timmolietsi.app.domain.model.ContactTarget
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.QuickPostPreview
import vn.timmolietsi.app.domain.repository.ContactRepository
import vn.timmolietsi.app.domain.repository.QuickPostRepository

private val PHONE_IN_TEXT = Regex("(\\+?84|0)[\\s.\\-]?\\d{2,3}([\\s.\\-]?\\d{3}){2}")

/** Gửi yêu cầu liên hệ. Kiểm tra ở app (phản hồi nhanh) và máy chủ kiểm tra lại (không tin app). */
class SendContactRequestUseCase(private val repo: ContactRepository) {
    suspend operator fun invoke(target: ContactTarget, message: String, myContact: String,
                                verify: Boolean = false): ContactRequest {
        val m = message.trim()
        if (m.length < 10) throw ValidationException("Hãy viết vài dòng: bạn là ai, vì sao muốn liên hệ.")
        if (PHONE_IN_TEXT.containsMatchIn(m)) {
            throw ValidationException("Đừng ghi số điện thoại trong lời nhắn: ghi vào ô liên hệ riêng tư bên dưới.")
        }
        return repo.send(target, m, myContact.trim(), if (verify) "verify" else "contact")
    }
}

/** Đăng bài một ô. Văn bản phải đủ dài để máy đọc được thông tin. */
class QuickPostUseCase(private val repo: QuickPostRepository) {
    suspend fun preview(text: String, kind: PostKind?): QuickPostPreview {
        if (text.trim().length < 20) throw ValidationException("Hãy kể ít nhất vài câu: họ tên, quê, năm hy sinh…")
        return repo.parse(text.trim(), kind)
    }

    suspend fun submit(text: String, kind: PostKind, contactInfo: String, fields: Map<String, String>): Post {
        if (text.trim().length < 20) throw ValidationException("Hãy kể ít nhất vài câu: họ tên, quê, năm hy sinh…")
        return repo.create(text.trim(), kind, contactInfo.trim(), fields)
    }
}
