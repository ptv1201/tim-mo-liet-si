package vn.timmolietsi.app.fakes

import vn.timmolietsi.app.domain.DomainException
import vn.timmolietsi.app.domain.model.AdminUser
import vn.timmolietsi.app.domain.model.Author
import vn.timmolietsi.app.domain.model.Comment
import vn.timmolietsi.app.domain.model.GraveInfo
import vn.timmolietsi.app.domain.model.MartyrRecord
import vn.timmolietsi.app.domain.model.MatchDecision
import vn.timmolietsi.app.domain.model.MatchReview
import vn.timmolietsi.app.domain.model.MatchSummary
import vn.timmolietsi.app.domain.model.MatchingRun
import vn.timmolietsi.app.domain.model.ModContactRequest
import vn.timmolietsi.app.domain.model.ModerationSummary
import vn.timmolietsi.app.domain.model.Page
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.PostDraft
import vn.timmolietsi.app.domain.model.PostKind
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.ReportItem
import vn.timmolietsi.app.domain.model.ReviewStatus
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.model.User
import vn.timmolietsi.app.domain.model.UserAction
import vn.timmolietsi.app.domain.repository.AdminRepository
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.repository.ListQuery
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.PostRepository

/* Repository giả cho unit test: chạy trong bộ nhớ, không gọi mạng. */

fun samplePost(id: Long = 1, draft: PostDraft = PostDraft(title = "t"), review: ReviewStatus = ReviewStatus.PENDING) = Post(
    id = id, kind = draft.kind, status = "active", reviewStatus = review, reviewNote = "", title = draft.title, body = draft.body,
    author = Author(1, "A", draft.posterRole), posterRole = draft.posterRole, isOwner = true, martyr = draft.martyr,
    grave = draft.grave, relics = draft.relics, burialStory = draft.burialStory, scamFlag = false, commentCount = 0,
    images = emptyList(), createdAt = "2026-11-13",
)

class FakeAuthRepository(var failLogin: Boolean = false) : AuthRepository {
    var registeredEmail: String? = null
    var registeredRole: ProviderRole? = null
    var loggedInEmail: String? = null
    override val isLoggedIn get() = loggedInEmail != null
    override var serverUrl = "http://127.0.0.1:8000/api/"
    override suspend fun login(email: String, password: String) {
        if (failLogin) throw DomainException("Email hoặc mật khẩu không đúng.", DomainException.Kind.VALIDATION)
        loggedInEmail = email
    }
    override suspend fun register(email: String, password: String, displayName: String, role: ProviderRole, acceptTerms: Boolean) {
        registeredEmail = email; registeredRole = role; loggedInEmail = email
    }
    override suspend fun logout() { loggedInEmail = null }
    override suspend fun currentUser() = User(loggedInEmail ?: "", "A", "", ProviderRole.RELATIVE, SystemRole.USER)
    override suspend fun updateProfile(displayName: String, phone: String, role: ProviderRole) = User("", displayName, phone, role, SystemRole.USER)
    override suspend fun deleteAccount() {}
}

class FakePostRepository : PostRepository {
    val created = mutableListOf<PostDraft>()
    override suspend fun myPosts() = emptyList<Post>()
    override suspend fun post(id: Long) = samplePost(id)
    override suspend fun create(draft: PostDraft): Post { created += draft; return samplePost(created.size.toLong(), draft) }
    override suspend fun update(id: Long, draft: PostDraft) = samplePost(id, draft)
    override suspend fun markResolved(id: Long) = samplePost(id)
    override suspend fun delete(id: Long) {}
    override suspend fun comments(postId: Long) = emptyList<Comment>()
    override suspend fun addComment(postId: Long, body: String, parentId: Long?) = Comment(1, parentId, Author(1, "A", null), body, false, "")
    override suspend fun reportPost(id: Long, reason: String) {}
    override suspend fun reportComment(id: Long, reason: String) {}
    override suspend fun blockUser(userId: Long) {}
    override suspend fun uploadImage(postId: Long, bytes: ByteArray, mime: String) { uploaded += "img:$postId" }
    val uploaded = mutableListOf<String>()
    override suspend fun uploadFile(postId: Long, bytes: ByteArray, mime: String, fileName: String) { uploaded += "file:$postId:$fileName" }
    override suspend fun removeFile(postId: Long, fileId: Long) {}
    override suspend fun imageBytes(url: String) = ByteArray(0)
}

class FakeModerationRepository : ModerationRepository {
    override suspend fun summary() = ModerationSummary(pendingPosts = 2)
    /** 25 bài: trang 1 có 20, trang 2 có 5 (giống phân trang máy chủ) */
    var totalPosts = 2
    val queries = mutableListOf<ListQuery>()
    override suspend fun pendingPosts(filter: String, q: ListQuery): Page<Post> {
        queries += q
        val ids = (1L..totalPosts).toList().drop((q.page - 1) * 20).take(20)
        return Page(ids.map { samplePost(it) }, if (q.page * 20 < totalPosts) q.page + 1 else null, totalPosts)
    }
    override suspend fun reviewPost(id: Long, approve: Boolean, note: String) =
        samplePost(id, review = if (approve) ReviewStatus.APPROVED else ReviewStatus.REJECTED)
    val deleted = mutableListOf<Long>()
    override suspend fun deletePost(id: Long, note: String) { deleted += id }
    override suspend fun matches(status: String, kind: String?, q: ListQuery) = Page(emptyList<MatchSummary>(), null, 0)
    override suspend fun matchReview(id: Long): MatchReview = error("không dùng trong test")
    override suspend fun decideMatch(id: Long, decision: MatchDecision, note: String): MatchReview = error("không dùng trong test")
    override suspend fun reports(q: ListQuery) = Page(emptyList<ReportItem>(), null, 0)
    override suspend fun contactRequests(status: String, q: ListQuery) = Page(emptyList<ModContactRequest>(), null, 0)
    override suspend fun actContact(id: Long, action: String, note: String, providerConsent: Boolean): ModContactRequest =
        error("không dùng trong test")
    override suspend fun resolveReport(id: Long, hide: Boolean): ReportItem = error("không dùng trong test")
    override suspend fun verifyRecord(id: Long, status: String, note: String): MartyrRecord = error("không dùng trong test")
    var runs = 0
    var running = false
    override suspend fun matchingStatus() = MatchingRun(state = if (running) "running" else "done", pendingTotal = if (running) 3 else 0)
    override suspend fun runMatching(mode: String): MatchingRun { runs++; running = false; return MatchingRun(state = "running", modeLabel = mode) }
    var cancels = 0
    override suspend fun cancelMatching(): MatchingRun { cancels++; return MatchingRun(state = "running", cancelRequested = true) }
}

class FakeAdminRepository : AdminRepository {
    override suspend fun users(query: String, filter: String) = emptyList<AdminUser>()
    override suspend fun act(userId: Long, action: UserAction, reason: String) = AdminUser(
        userId, "u@x.vn", "U", ProviderRole.RELATIVE,
        if (action == UserAction.MAKE_MODERATOR) SystemRole.MODERATOR else SystemRole.USER,
        isActive = action != UserAction.LOCK, postCount = 0, reportCount = 0,
    )
}

@Suppress("unused")
private val keep = listOf(PostKind.SEEKING, GraveInfo())
