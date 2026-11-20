package vn.timmolietsi.app.presentation.moderation

import kotlinx.coroutines.Job
import kotlinx.coroutines.delay
import vn.timmolietsi.app.domain.model.MatchSummary
import vn.timmolietsi.app.domain.model.MatchingRun
import vn.timmolietsi.app.domain.model.ModerationSummary
import vn.timmolietsi.app.domain.model.Post
import vn.timmolietsi.app.domain.model.ReportItem
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.ReviewPostUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel

enum class ModTab(val label: String) { POSTS("Bài chờ duyệt"), MATCHES("Cặp khớp"), REPORTS("Báo cáo") }

/** Bộ lọc cặp khớp: bài tìm mộ có kết quả / bản ghi nghi trùng / đã duyệt chưa gửi / chờ kết nối liên hệ. */
enum class MatchFilter(val label: String, val status: String, val kind: String?) {
    POSTS("Tìm mộ ↔ thông tin", "pending", "posts"),
    DUPLICATES("Nghi trùng bản ghi", "pending", "duplicate_records"),
    APPROVED("Đã duyệt, chưa gửi", "approved", null),
    CONTACT("Chờ kết nối liên hệ", "contact", null),
}

data class ModerationState(
    val role: SystemRole = SystemRole.USER,
    val summary: ModerationSummary = ModerationSummary(),
    val tab: ModTab = ModTab.POSTS,
    val posts: List<Post> = emptyList(),
    val postFilter: String = "pending",
    val matches: List<MatchSummary> = emptyList(),
    val matchFilter: MatchFilter = MatchFilter.POSTS,
    val matchTotal: Int = 0,
    val reports: List<ReportItem> = emptyList(),
    val loading: Boolean = false,
    val error: String? = null,
    /** Chỉ quản trị viên: trạng thái lượt quét so khớp (null = không có quyền / chưa tải) */
    val matching: MatchingRun? = null,
)

sealed interface ModerationAction {
    data object Refresh : ModerationAction
    data class Tab(val tab: ModTab) : ModerationAction
    data class PostFilter(val v: String) : ModerationAction
    data class MatchFilterChanged(val v: MatchFilter) : ModerationAction
    data class ReviewPost(val id: Long, val approve: Boolean, val note: String) : ModerationAction
    data class ResolveReport(val id: Long, val hide: Boolean) : ModerationAction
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
) : MviViewModel<ModerationState, ModerationAction, ModerationEffect>(ModerationState()) {

    private val onErr: (vn.timmolietsi.app.domain.DomainException) -> Unit = { e ->
        setState { copy(loading = false) }
        emit(ModerationEffect.Toast(e.message ?: "Có lỗi xảy ra."))
    }

    override fun onAction(action: ModerationAction) {
        when (action) {
            ModerationAction.Refresh -> refresh()
            is ModerationAction.Tab -> { setState { copy(tab = action.tab) }; loadTab() }
            is ModerationAction.PostFilter -> { setState { copy(postFilter = action.v) }; loadTab() }
            is ModerationAction.MatchFilterChanged -> { setState { copy(matchFilter = action.v) }; loadTab() }
            is ModerationAction.ReviewPost -> launch(onErr) {
                reviewPost(action.id, action.approve, action.note)
                setState { copy(posts = posts.filterNot { it.id == action.id }) }
                emit(ModerationEffect.Toast(if (action.approve) "Đã duyệt: bài hiển thị công khai và vào kho so khớp." else "Đã trả bài về cho người đăng sửa."))
                loadSummary()
            }
            is ModerationAction.ResolveReport -> launch(onErr) {
                repo.resolveReport(action.id, action.hide)
                setState { copy(reports = reports.filterNot { it.id == action.id }) }
                emit(ModerationEffect.Toast(if (action.hide) "Đã ẩn nội dung vi phạm." else "Đã bỏ qua báo cáo."))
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

    private fun loadTab() {
        setState { copy(loading = true) }
        launch(onErr) {
            when (currentState.tab) {
                ModTab.POSTS -> { val list = repo.pendingPosts(currentState.postFilter).items; setState { copy(posts = list) } }
                ModTab.MATCHES -> {
                    val f = currentState.matchFilter
                    val page = repo.matches(f.status, f.kind)
                    setState { copy(matches = page.items, matchTotal = page.total) }
                }
                ModTab.REPORTS -> { val list = repo.reports(); setState { copy(reports = list) } }
            }
            setState { copy(loading = false) }
        }
    }
}
