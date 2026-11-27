package vn.timmolietsi.app.domain.repository

import vn.timmolietsi.app.domain.model.ContactRequest
import vn.timmolietsi.app.domain.model.ContactTarget
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.QuickPostPreview

/** Đăng bài bằng một ô văn bản: máy đọc trước để người đăng xem lại, rồi mới gửi. */
interface QuickPostRepository {
    suspend fun parse(text: String, kind: PostKind?): QuickPostPreview
    suspend fun create(text: String, kind: PostKind, contactInfo: String, fields: Map<String, String>): Post
}

/** Yêu cầu liên hệ từ kết quả tìm kiếm (đi qua người đăng và người kiểm duyệt). */
interface ContactRepository {
    suspend fun send(target: ContactTarget, message: String, myContact: String, kind: String = "contact"): ContactRequest
    suspend fun list(box: String?): List<ContactRequest>
    suspend fun respond(id: Long, accept: Boolean): ContactRequest
}
