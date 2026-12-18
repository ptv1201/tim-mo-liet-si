package vn.timmolietsi.app.domain.repository

import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.AppConfig
import vn.timmolietsi.app.domain.model.AppNotification
import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.MartyrRecord
import vn.timmolietsi.app.domain.model.MatchDecision
import vn.timmolietsi.app.domain.model.MatchReview
import vn.timmolietsi.app.domain.model.MatchSummary
import vn.timmolietsi.app.domain.model.MatchingRun
import vn.timmolietsi.app.domain.model.ModContactRequest
import vn.timmolietsi.app.domain.model.ModerationSummary
import vn.timmolietsi.app.domain.model.MyMatch
import vn.timmolietsi.app.domain.model.Page
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.Province
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.ReportItem
import vn.timmolietsi.app.domain.model.SearchPage
import vn.timmolietsi.app.domain.model.SearchQuery
import vn.timmolietsi.app.domain.model.User
import vn.timmolietsi.app.domain.model.UserAction

/**
 * Hợp đồng tầng domain. Tầng data hiện thực bằng REST API; tầng presentation chỉ biết các interface này.
 * Mọi hàm ném [vn.timmolietsi.app.domain.DomainException] khi lỗi.
 */
interface AuthRepository {
    val isLoggedIn: Boolean
    suspend fun login(email: String, password: String)
    suspend fun register(email: String, password: String, displayName: String, role: ProviderRole, acceptTerms: Boolean)
    suspend fun logout()
    suspend fun currentUser(): User
    suspend fun updateProfile(displayName: String, phone: String, role: ProviderRole): User
    suspend fun deleteAccount()
    var serverUrl: String
}

interface PostRepository {
    suspend fun myPosts(): List<Post>
    suspend fun post(id: Long): Post
    suspend fun create(draft: PostDraft): Post
    suspend fun update(id: Long, draft: PostDraft): Post
    suspend fun markResolved(id: Long): Post
    suspend fun delete(id: Long)
    suspend fun comments(postId: Long): List<Comment>
    suspend fun addComment(postId: Long, body: String, parentId: Long?): Comment
    suspend fun reportPost(id: Long, reason: String)
    suspend fun reportComment(id: Long, reason: String)
    suspend fun blockUser(userId: Long)
    suspend fun uploadImage(postId: Long, bytes: ByteArray, mime: String)
    /** Đính kèm file (Excel/CSV/PDF/Word) vào bài. */
    suspend fun uploadFile(postId: Long, bytes: ByteArray, mime: String, fileName: String)
    suspend fun removeFile(postId: Long, fileId: Long)
    suspend fun imageBytes(url: String): ByteArray
}

interface SearchRepository {
    suspend fun search(query: SearchQuery, page: Int): SearchPage
    suspend fun record(id: Long): MartyrRecord
    suspend fun provinces(): List<Province>
}

interface NotificationRepository {
    suspend fun notifications(): List<AppNotification>
    suspend fun unreadCount(): Int
    suspend fun markRead(id: Long)
    suspend fun markAllRead()
    suspend fun delete(id: Long)
    /** Xóa mọi thông báo đã đọc; trả về số đã xóa. */
    suspend fun clearRead(): Int
    suspend fun myMatches(): List<MyMatch>
    suspend fun consent(matchId: Long): MyMatch
}

/** Trang + khoảng ngày (YYYY-MM-DD, null = không giới hạn) cho các danh sách của kiểm duyệt. */
data class ListQuery(val page: Int = 1, val dateFrom: String? = null, val dateTo: String? = null)

interface ModerationRepository {
    suspend fun summary(): ModerationSummary
    suspend fun pendingPosts(filter: String, q: ListQuery = ListQuery()): Page<Post>
    suspend fun reviewPost(id: Long, approve: Boolean, note: String): Post
    /** Xóa hẳn bài (bài rác / bài thử / bài trả về không sửa), kèm lý do gửi người đăng. */
    suspend fun deletePost(id: Long, note: String)
    suspend fun matches(status: String, kind: String?, q: ListQuery = ListQuery()): Page<MatchSummary>
    suspend fun matchReview(id: Long): MatchReview
    suspend fun decideMatch(id: Long, decision: MatchDecision, note: String): MatchReview
    suspend fun reports(q: ListQuery = ListQuery()): Page<ReportItem>
    suspend fun resolveReport(id: Long, hide: Boolean): ReportItem
    /** Yêu cầu liên hệ từ tìm kiếm chờ kiểm duyệt chuyển (status: waiting_mod | all). */
    suspend fun contactRequests(status: String, q: ListQuery = ListQuery()): Page<ModContactRequest>
    /** action: forwarded | closed (kết nối) hoặc answered | closed (xác minh). */
    suspend fun actContact(id: Long, action: String, note: String, providerConsent: Boolean): ModContactRequest
    suspend fun verifyRecord(id: Long, status: String, note: String): MartyrRecord
    /** Chỉ quản trị viên: xem trạng thái / bắt đầu quét so khớp ("quick" hoặc "deep"). */
    suspend fun matchingStatus(): MatchingRun
    suspend fun runMatching(mode: String): MatchingRun
    suspend fun cancelMatching(): MatchingRun
}

interface ConfigRepository {
    suspend fun appConfig(): AppConfig
}

interface AdminRepository {
    suspend fun users(query: String, filter: String): List<AdminUser>
    suspend fun act(userId: Long, action: UserAction, reason: String): AdminUser
}
