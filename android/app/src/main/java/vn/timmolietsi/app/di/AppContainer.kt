package vn.timmolietsi.app.di

import android.content.Context
import vn.timmolietsi.app.data.local.SessionStore
import vn.timmolietsi.app.data.remote.HttpClient
import vn.timmolietsi.app.data.repository.AdminRepositoryImpl
import vn.timmolietsi.app.data.repository.AuthRepositoryImpl
import vn.timmolietsi.app.data.repository.ContactRepositoryImpl
import vn.timmolietsi.app.data.repository.DataRepositoryImpl
import vn.timmolietsi.app.data.repository.QuickPostRepositoryImpl
import vn.timmolietsi.app.data.repository.ConfigRepositoryImpl
import vn.timmolietsi.app.data.repository.ModerationRepositoryImpl
import vn.timmolietsi.app.data.repository.NotificationRepositoryImpl
import vn.timmolietsi.app.data.repository.PostRepositoryImpl
import vn.timmolietsi.app.data.repository.SearchRepositoryImpl
import vn.timmolietsi.app.domain.repository.AdminRepository
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.repository.ConfigRepository
import vn.timmolietsi.app.domain.repository.ContactRepository
import vn.timmolietsi.app.domain.repository.DataRepository
import vn.timmolietsi.app.domain.repository.QuickPostRepository
import vn.timmolietsi.app.domain.repository.ModerationRepository
import vn.timmolietsi.app.domain.repository.NotificationRepository
import vn.timmolietsi.app.domain.repository.PostRepository
import vn.timmolietsi.app.domain.repository.SearchRepository
import vn.timmolietsi.app.domain.usecase.DecideMatchUseCase
import vn.timmolietsi.app.domain.usecase.GetCurrentUserUseCase
import vn.timmolietsi.app.domain.usecase.LoginUseCase
import vn.timmolietsi.app.domain.usecase.ManageUserUseCase
import vn.timmolietsi.app.domain.usecase.QuickPostUseCase
import vn.timmolietsi.app.domain.usecase.SendContactRequestUseCase
import vn.timmolietsi.app.domain.usecase.RegisterUseCase
import vn.timmolietsi.app.domain.usecase.ReviewPostUseCase
import vn.timmolietsi.app.domain.usecase.SavePostUseCase
import vn.timmolietsi.app.domain.usecase.SearchUseCase

/**
 * Dependency injection thủ công: nơi DUY NHẤT nối tầng data vào interface của tầng domain.
 * Muốn đổi sang Hilt/Koin sau này chỉ cần thay file này.
 */
class AppContainer(context: Context) {
    private val session = SessionStore(context.applicationContext)
    private val http = HttpClient(session)

    val authRepository: AuthRepository = AuthRepositoryImpl(http, session)
    val postRepository: PostRepository = PostRepositoryImpl(http)
    val searchRepository: SearchRepository = SearchRepositoryImpl(http)
    val notificationRepository: NotificationRepository = NotificationRepositoryImpl(http)
    val moderationRepository: ModerationRepository = ModerationRepositoryImpl(http)
    val adminRepository: AdminRepository = AdminRepositoryImpl(http)
    val configRepository: ConfigRepository = ConfigRepositoryImpl(http)
    val quickPostRepository: QuickPostRepository = QuickPostRepositoryImpl(http)
    val contactRepository: ContactRepository = ContactRepositoryImpl(http)
    val dataRepository: DataRepository = DataRepositoryImpl(http)

    val login = LoginUseCase(authRepository)
    val register = RegisterUseCase(authRepository)
    val currentUser = GetCurrentUserUseCase(authRepository)
    val savePost = SavePostUseCase(postRepository)
    val search = SearchUseCase(searchRepository)
    val reviewPost = ReviewPostUseCase(moderationRepository)
    val decideMatch = DecideMatchUseCase(moderationRepository)
    val manageUser = ManageUserUseCase(adminRepository)
    val quickPost = QuickPostUseCase(quickPostRepository)
    val sendContact = SendContactRequestUseCase(contactRepository)
}
