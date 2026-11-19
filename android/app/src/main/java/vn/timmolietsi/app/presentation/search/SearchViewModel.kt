package vn.timmolietsi.app.presentation.search

import vn.timmolietsi.app.domain.DomainException
import vn.timmolietsi.app.domain.model.Province
import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.model.SearchItem
import vn.timmolietsi.app.domain.model.SearchQuery
import vn.timmolietsi.app.domain.model.SourceFilter
import vn.timmolietsi.app.domain.model.SystemRole
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.NotificationRepository
import vn.timmolietsi.app.domain.repository.SearchRepository
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.SearchUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel

data class SearchState(
    val query: SearchQuery = SearchQuery(),
    val items: List<SearchItem> = emptyList(),
    val countPosts: Int = 0,
    val countRecords: Int = 0,
    val nextPage: Int? = null,
    val loading: Boolean = false,
    val error: String? = null,
    val provinces: List<Province> = emptyList(),
    val unread: Int = 0,
    val systemRole: SystemRole = SystemRole.USER,
    val pendingWork: Int = 0,
)

sealed interface SearchAction {
    data object Start : SearchAction
    data class Text(val v: String) : SearchAction
    data object Submit : SearchAction
    data class Source(val v: SourceFilter) : SearchAction
    data class ProvinceFilter(val code: String) : SearchAction
    data class RoleFilter(val role: ProviderRole?) : SearchAction
    data object LoadMore : SearchAction
}

sealed interface SearchEffect {
    data object SessionExpired : SearchEffect
}

private const val REFRESH_AFTER_MS = 60_000L

class SearchViewModel(
    private val search: SearchUseCase,
    private val searchRepo: SearchRepository,
    private val currentUser: GetCurrentUserUseCase,
    private val notifications: NotificationRepository,
    private val moderation: ModerationRepository,
) : MviViewModel<SearchState, SearchAction, SearchEffect>(SearchState()) {

    private var started = false
    private var lastLoadedAt = 0L

    override fun onAction(action: SearchAction) {
        when (action) {
            SearchAction.Start -> start()
            is SearchAction.Text -> setState { copy(query = query.copy(text = action.v)) }
            SearchAction.Submit -> load(reset = true)
            is SearchAction.Source -> { setState { copy(query = query.copy(source = action.v)) }; load(true) }
            is SearchAction.ProvinceFilter -> { setState { copy(query = query.copy(province = action.code)) }; load(true) }
            is SearchAction.RoleFilter -> { setState { copy(query = query.copy(providerRole = action.role)) }; load(true) }
            SearchAction.LoadMore -> if (currentState.nextPage != null && !currentState.loading) load(reset = false)
        }
    }

    /** Gọi mỗi khi màn hình hiện lại: làm mới số thông báo, việc chờ duyệt; lần đầu thì tải kết quả. */
    private fun start() {
        launch(onError = ::handle) {
            val me = currentUser()
            setState { copy(systemRole = me.systemRole) }
            val unread = notifications.unreadCount()
            setState { copy(unread = unread) }
            if (me.systemRole.canModerate) {
                val s = moderation.summary()
                setState { copy(pendingWork = s.pendingPosts + s.pendingMatches + s.openReports + s.contactRequests) }
            }
        }
        if (!started) {
            started = true
            launch { val list = searchRepo.provinces(); setState { copy(provinces = list) } }
            load(reset = true)
        } else if (System.currentTimeMillis() - lastLoadedAt > REFRESH_AFTER_MS) {
            // Quay lại app sau một lúc: tự tải lại để luôn thấy dữ liệu mới nhất, không cần người dùng thao tác
            load(reset = true)
        }
    }

    private fun load(reset: Boolean) {
        val page = if (reset) 1 else currentState.nextPage ?: return
        setState { copy(loading = true, error = null) }
        launch(onError = ::handle) {
            val res = search(currentState.query, page)
            if (reset) lastLoadedAt = System.currentTimeMillis()
            setState {
                copy(
                    items = if (reset) res.items else items + res.items, nextPage = res.nextPage,
                    countPosts = res.countPosts, countRecords = res.countRecords, loading = false,
                )
            }
        }
    }

    private fun handle(e: DomainException) {
        setState { copy(loading = false, error = e.message) }
        if (e.kind == DomainException.Kind.UNAUTHORIZED) emit(SearchEffect.SessionExpired)
    }
}
