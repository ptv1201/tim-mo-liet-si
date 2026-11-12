package vn.timmolietsi.app.domain.usecase

import vn.timmolietsi.app.domain.ValidationException
import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.MatchDecision
import vn.timmolietsi.app.domain.model.MatchReview
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.SearchPage
import vn.timmolietsi.app.domain.model.SearchQuery
import vn.timmolietsi.app.domain.model.User
import vn.timmolietsi.app.domain.model.UserAction
import vn.timmolietsi.app.domain.repository.AdminRepository
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.repository.SearchRepository

/*
 * Use case = một hành động nghiệp vụ, chứa luật kiểm tra dữ liệu. Không phụ thuộc Android
 * nên kiểm thử được bằng JUnit thuần (xem app/src/test).
 */

private val EMAIL = Regex("^[^@\\s]+@[^@\\s]+\\.[^@\\s]+$")
private const val MIN_YEAR = 1880
private const val MAX_YEAR = 2030

class LoginUseCase(private val auth: AuthRepository) {
    suspend operator fun invoke(email: String, password: String) {
        val e = email.trim().lowercase()
        if (!EMAIL.matches(e)) throw ValidationException("Email không hợp lệ.")
        if (password.isBlank()) throw ValidationException("Vui lòng nhập mật khẩu.")
        auth.login(e, password)
    }
}

class RegisterUseCase(private val auth: AuthRepository) {
    suspend operator fun invoke(email: String, password: String, name: String, role: ProviderRole, acceptTerms: Boolean) {
        val e = email.trim().lowercase()
        if (name.isBlank()) throw ValidationException("Vui lòng nhập tên hiển thị.")
        if (!EMAIL.matches(e)) throw ValidationException("Email không hợp lệ.")
        if (password.length < 8) throw ValidationException("Mật khẩu cần ít nhất 8 ký tự.")
        if (!acceptTerms) throw ValidationException("Bạn cần đồng ý điều khoản xử lý dữ liệu cá nhân.")
        auth.register(e, password, name.trim(), role, acceptTerms)
    }
}

class GetCurrentUserUseCase(private val auth: AuthRepository) {
    suspend operator fun invoke(): User = auth.currentUser()
}

/**
 * Đăng hoặc sửa bài. Luật (theo phân tích nghiệp vụ): chỉ bắt buộc vài trường cốt lõi vì người dùng
 * thường nhớ không đầy đủ; bài cung cấp thông tin cần nơi an táng hoặc mô tả/lời kể.
 */
class SavePostUseCase(private val posts: PostRepository) {
    fun validate(d: PostDraft) {
        if (d.title.isBlank()) throw ValidationException("Vui lòng nhập tiêu đề.")
        if (d.martyr.name.isBlank() && d.body.isBlank() && d.burialStory.isBlank()) {
            throw ValidationException("Cần ít nhất họ tên liệt sĩ, nội dung mô tả hoặc lời kể.")
        }
        if (d.kind == PostKind.PROVIDING && d.grave.cemetery.isBlank() && d.burialStory.isBlank() && d.body.isBlank()) {
            throw ValidationException("Bài cung cấp thông tin cần tên nghĩa trang, lời kể vị trí chôn cất hoặc mô tả.")
        }
        listOf(
            "Năm sinh" to d.martyr.birthYear, "Năm nhập ngũ" to d.martyr.enlistYear, "Năm hy sinh" to d.martyr.deathYear,
        ).forEach { (label, y) ->
            if (y != null && y !in MIN_YEAR..MAX_YEAR) throw ValidationException("$label không hợp lệ.")
        }
        val b = d.martyr.birthYear
        val death = d.martyr.deathYear
        if (b != null && death != null && death < b) throw ValidationException("Năm hy sinh không thể trước năm sinh.")
    }

    suspend operator fun invoke(editId: Long?, draft: PostDraft): Post {
        val d = draft.copy(title = draft.title.trim(), body = draft.body.trim())
        validate(d)
        return if (editId == null) posts.create(d) else posts.update(editId, d)
    }
}

class SearchUseCase(private val search: SearchRepository) {
    suspend operator fun invoke(query: SearchQuery, page: Int = 1): SearchPage =
        search.search(query.copy(text = query.text.trim()), page)
}

class ReviewPostUseCase(private val mod: ModerationRepository) {
    suspend operator fun invoke(id: Long, approve: Boolean, note: String): Post {
        if (!approve && note.isBlank()) throw ValidationException("Cần ghi lý do từ chối để người đăng sửa lại.")
        return mod.reviewPost(id, approve, note.trim())
    }
}

class DecideMatchUseCase(private val mod: ModerationRepository) {
    suspend operator fun invoke(id: Long, decision: MatchDecision, note: String): MatchReview {
        if (decision == MatchDecision.REJECT && note.isBlank()) {
            throw ValidationException("Ghi ngắn lý do từ chối để lần sau không đề xuất lại nhầm.")
        }
        return mod.decideMatch(id, decision, note.trim())
    }
}

class ManageUserUseCase(private val admin: AdminRepository) {
    suspend operator fun invoke(userId: Long, action: UserAction, reason: String): AdminUser {
        if (action == UserAction.LOCK && reason.isBlank()) {
            throw ValidationException("Cần ghi lý do khóa tài khoản (đăng thông tin sai, spam, lừa đảo…).")
        }
        return admin.act(userId, action, reason.trim())
    }
}
