package vn.timmolietsi.app.presentation.moderation

import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import vn.timmolietsi.app.domain.model.MatchSummary
import vn.timmolietsi.app.domain.model.MatchingRun
import vn.timmolietsi.app.domain.model.ModContactRequest
import vn.timmolietsi.app.domain.model.ModerationSummary
import vn.timmolietsi.app.domain.model.Page
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.ReportItem
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.repository.ListQuery
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.ReviewPostUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel
import java.time.LocalDate

enum class ModTab(val label: String) {
    POSTS("Bài chờ duyệt"), MATCHES("Cặp khớp"), CONTACTS("Liên hệ"), REPORTS("Báo cáo");

    companion object {
        fun of(code: String?) = when (code) { "contacts" -> CONTACTS; "matches" -> MATCHES; "reports" -> REPORTS; else -> POSTS }
    }
}

/** Bộ lọc cặp khớp: bài tìm mộ có kết quả / bản ghi nghi trùng / đã duyệt chưa gửi / chờ kết nối liên hệ. */
enum class MatchFilter(val label: String, val status: String, val kind: String?) {
    POSTS("Tìm mộ ↔ thông tin", "pending", "posts"),
    DUPLICATES("Nghi trùng bản ghi", "pending", "duplicate_records"),
    APPROVED("Đã duyệt, chưa gửi", "approved", null),
    CONTACT("Chờ kết nối liên hệ", "contact", null),
}

/** Lọc theo ngày đăng (bài, báo cáo, yêu cầu liên hệ) / ngày cập nhật (cặp khớp). Ngày dạng YYYY-MM-DD. */
data class DateFilter(val label: String = "Mọi ngày", val from: String? = null, val to: String? = null) {
    val isAll get() = from == null && to == null

    companion object {
        fun lastDays(label: String, days: Long, today: LocalDate = LocalDate.now()) =
            DateFilter(label, today.minusDays(days - 1).toString(), today.toString())
        fun range(from: LocalDate, to: LocalDate) =
            DateFilter(if (from == to) "Ngày $from" else "$from → $to", from.toString(), to.toString())
    }
}

/** Một danh sách có phân trang: tải trang đầu, kéo tới cuối thì tải tiếp. */
data class Paged<T>(val items: List<T> = emptyList(), val next: Int? = null, val total: Int = 0) {
    fun append(p: Page<T>) = Paged(items + p.items, p.nextPage, p.total)
    fun without(pred: (T) -> Boolean) = items.count(pred).let { n -> copy(items = items.filterNot(pred), total = total - n) }

    companion object { fun <T> of(p: Page<T>) = Paged(p.items, p.nextPage, p.total) }
}

data class ModerationState(
    val role: SystemRole = SystemRole.USER,
    val summary: ModerationSummary = ModerationSummary(),
    val tab: ModTab = ModTab.POSTS,
    val posts: Paged<Post> = Paged(),
    val postFilter: String = "pending",
    val matches: Paged<MatchSummary> = Paged(),
    val matchFilter: MatchFilter = MatchFilter.POSTS,
    val reports: Paged<ReportItem> = Paged(),
    val contacts: Paged<ModContactRequest> = Paged(),
    val contactFilter: String = "waiting_mod",
    val dateFilter: DateFilter = DateFilter(),
    val loading: Boolean = false,
    val loadingMore: Boolean = false,
    val error: String? = null,
    /** Chỉ quản trị viên: trạng thái lượt quét so khớp (null = không có quyền / chưa tải) */
    val matching: MatchingRun? = null,
) {
    val matchTotal get() = matches.total
    val canLoadMore get() = when (tab) {
        ModTab.POSTS -> posts.next; ModTab.MATCHES -> matches.next
        ModTab.CONTACTS -> contacts.next; ModTab.REPORTS -> reports.next
    } != null
}

sealed interface ModerationAction {
    data object Refresh : ModerationAction
    data class Tab(val tab: ModTab) : ModerationAction
    data class PostFilter(val v: String) : ModerationAction
    data class MatchFilterChanged(val v: MatchFilter) : ModerationAction
    data class ContactFilter(val v: String) : ModerationAction
    data class DateFilterChanged(val v: DateFilter) : ModerationAction
    /** Kéo tới cuối danh sách: tải trang tiếp theo */
    data object LoadMore : ModerationAction
    data class ReviewPost(val id: Long, val approve: Boolean, val note: String) : ModerationAction
    data class DeletePost(val id: Long, val note: String) : ModerationAction
    data class ResolveReport(val id: Long, val hide: Boolean) : ModerationAction
    data class ActContact(val id: Long, val action: String, val note: String, val providerConsent: Boolean = false) :
        ModerationAction
    /** Quản trị viên bấm nút quét so khớp: "quick" (nội dung mới/sửa) hoặc "deep" (quét kỹ) */
    data class RunMatching(val mode: String) : ModerationAction
    data object CancelMatching : ModerationAction
}

sealed interface ModerationEffect {
    data class Toast(val msg: String) : ModerationEffect
}

class ModerationViewModel(
    private val repo: ModerationRepository,
    private val reviewPost: ReviewPostUseCase,
    private val currentUser: GetCurrentUserUseCase,
    initialTab: ModTab = ModTab.POSTS,
) : MviViewModel<ModerationState, ModerationAction, ModerationEffect>(ModerationState(tab = initialTab)) {

    private val onErr: (vn.timmolietsi.app.domain.DomainException) -> Unit = { e ->
        setState { copy(loading = false, loadingMore = false) }
        emit(ModerationEffect.Toast(e.message ?: "Có lỗi xảy ra."))
    }

    override fun onAction(action: ModerationAction) {
        when (action) {
            ModerationAction.Refresh -> refresh()
            is ModerationAction.Tab -> { setState { copy(tab = action.tab) }; loadTab() }
            is ModerationAction.PostFilter -> { setState { copy(postFilter = action.v) }; loadTab() }
            is ModerationAction.MatchFilterChanged -> { setState { copy(matchFilter = action.v) }; loadTab() }
            is ModerationAction.ContactFilter -> { setState { copy(contactFilter = action.v) }; loadTab() }
            is ModerationAction.DateFilterChanged -> { setState { copy(dateFilter = action.v) }; loadTab() }
            ModerationAction.LoadMore -> loadMore()
            is ModerationAction.ReviewPost -> launch(onErr) {
                reviewPost(action.id, action.approve, action.note)
                setState { copy(posts = posts.without { it.id == action.id }) }
                emit(ModerationEffect.Toast(
                    if (action.approve) "Đã duyệt: bài hiển thị công khai và vào kho so khớp."
                    else "Đã trả bài về. Người đăng nhận được lý do ngay trong mục Thông báo."))
                loadSummary()
            }
            is ModerationAction.DeletePost -> launch(onErr) {
                repo.deletePost(action.id, action.note)
                setState { copy(posts = posts.without { it.id == action.id }) }
                emit(ModerationEffect.Toast("Đã xóa bài. Người đăng được báo lý do."))
                loadSummary()
            }
            is ModerationAction.ResolveReport -> launch(onErr) {
                repo.resolveReport(action.id, action.hide)
                setState { copy(reports = reports.without { it.id == action.id }) }
                emit(ModerationEffect.Toast(if (action.hide) "Đã ẩn nội dung vi phạm." else "Đã bỏ qua báo cáo."))
                loadSummary()
            }
            is ModerationAction.ActContact -> launch(onErr) {
                val r = repo.actContact(action.id, action.action, action.note, action.providerConsent)
                setState {
                    copy(contacts = if (contactFilter == "waiting_mod") contacts.without { it.id == r.id }
                    else contacts.copy(items = contacts.items.map { if (it.id == r.id) r else it }))
                }
                emit(ModerationEffect.Toast(when (action.action) {
                    "forwarded" -> "Đã chuyển liên hệ. Hai bên nhận được thông tin liên lạc của nhau."
                    "answered" -> "Đã gửi kết quả xác minh cho người hỏi."
                    else -> "Đã đóng yêu cầu, người gửi nhận được lý do."
                }))
                loadSummary()
            }
            is ModerationAction.RunMatching -> launch(onErr) {
                val st = repo.runMatching(action.mode)
                setState { copy(matching = st) }
                emit(ModerationEffect.Toast("Đã bắt đầu quét so khớp."))
                pollMatching()
            }
            ModerationAction.CancelMatching -> launch(onErr) {
                val st = repo.cancelMatching()
                setState { copy(matching = st) }
                emit(ModerationEffect.Toast("Đã gửi lệnh dừng. Phần đã quét được giữ lại."))
            }
        }
    }

    private fun refresh() {
        launch(onErr) {
            val role = currentUser().systemRole
            setState { copy(role = role) }
            if (role.canAdminister) {
                val st = repo.matchingStatus()
                setState { copy(matching = st) }
                if (st.isRunning) pollMatching()
            }
        }
        loadSummary()
        loadTab()
    }

    private var polling: Job? = null

    /** Hỏi trạng thái mỗi 3 giây cho tới khi quét xong, rồi làm mới số liệu và danh sách. */
    private fun pollMatching() {
        if (polling?.isActive == true) return
        polling = launch(onErr) {
            while (true) {
                delay(3_000)
                val st = repo.matchingStatus()
                setState { copy(matching = st) }
                if (!st.isRunning) {
                    emit(ModerationEffect.Toast(
                        if (st.state == "failed") "Quét so khớp lỗi: ${st.error}"
                        else "Quét xong: ${st.newSuggestions} gợi ý chờ duyệt mới/cập nhật."
                    ))
                    loadSummary()
                    loadTab()
                    break
                }
            }
        }
    }

    private fun loadSummary() = launch(onErr) { val s = repo.summary(); setState { copy(summary = s) } }

    private fun query(page: Int) = currentState.dateFilter.let { ListQuery(page, it.from, it.to) }

    /** Tải lại trang 1 của tab đang mở (đổi tab / bộ lọc / làm mới). */
    private fun loadTab() {
        setState { copy(loading = true) }
        launch(onErr) {
            val s = currentState
            val q = query(1)
            when (s.tab) {
                ModTab.POSTS -> repo.pendingPosts(s.postFilter, q).let { setState { copy(posts = Paged.of(it)) } }
                ModTab.MATCHES -> repo.matches(s.matchFilter.status, s.matchFilter.kind, q)
                    .let { setState { copy(matches = Paged.of(it)) } }
                ModTab.CONTACTS -> repo.contactRequests(s.contactFilter, q).let { setState { copy(contacts = Paged.of(it)) } }
                ModTab.REPORTS -> repo.reports(q).let { setState { copy(reports = Paged.of(it)) } }
            }
            setState { copy(loading = false) }
        }
    }

    private fun loadMore() {
        val s = currentState
        if (s.loading || s.loadingMore || !s.canLoadMore) return
        setState { copy(loadingMore = true) }
        launch(onErr) {
            when (s.tab) {
                ModTab.POSTS -> repo.pendingPosts(s.postFilter, query(s.posts.next!!))
                    .let { setState { copy(posts = posts.append(it)) } }
                ModTab.MATCHES -> repo.matches(s.matchFilter.status, s.matchFilter.kind, query(s.matches.next!!))
                    .let { setState { copy(matches = matches.append(it)) } }
                ModTab.CONTACTS -> repo.contactRequests(s.contactFilter, query(s.contacts.next!!))
                    .let { setState { copy(contacts = contacts.append(it)) } }
                ModTab.REPORTS -> repo.reports(query(s.reports.next!!)).let { setState { copy(reports = reports.append(it)) } }
            }
            setState { copy(loadingMore = false) }
        }
    }
}
