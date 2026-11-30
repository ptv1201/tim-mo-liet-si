package vn.timmolietsi.app.presentation.navigation

import androidx.compose.runtime.Composable
import androidx.compose.runtime.CompositionLocalProvider
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.platform.LocalContext
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import vn.timmolietsi.app.TimMoApp
import vn.timmolietsi.app.presentation.admin.AdminUsersScreen
import vn.timmolietsi.app.presentation.admin.DataUpdateScreen
import vn.timmolietsi.app.presentation.auth.AuthScreen
import vn.timmolietsi.app.presentation.contact.ContactRequestsScreen
import vn.timmolietsi.app.presentation.common.LocalImageLoader
import vn.timmolietsi.app.presentation.moderation.MatchReviewScreen
import vn.timmolietsi.app.presentation.moderation.ModerationScreen
import vn.timmolietsi.app.presentation.notifications.MyMatchesScreen
import vn.timmolietsi.app.presentation.notifications.NotificationsScreen
import vn.timmolietsi.app.presentation.post.EditPostScreen
import vn.timmolietsi.app.presentation.post.PostDetailScreen
import vn.timmolietsi.app.presentation.post.QuickPostScreen
import vn.timmolietsi.app.presentation.profile.ProfileScreen
import vn.timmolietsi.app.presentation.record.RecordDetailScreen
import vn.timmolietsi.app.presentation.search.SearchScreen

object Routes {
    const val HOME = "home"
    const val POST = "post/{id}"
    const val RECORD = "record/{id}"
    const val EDIT = "edit/{id}"
    const val NOTIFICATIONS = "notifications"
    const val MY_MATCHES = "matches"
    const val PROFILE = "profile"
    const val MODERATION = "moderation?tab={tab}"
    const val MATCH_REVIEW = "moderation/match/{id}"
    const val ADMIN_USERS = "admin/users"
    const val QUICK = "quick"
    const val DATA_UPDATE = "admin/data"
    const val CONTACTS = "contacts"
    fun post(id: Long) = "post/$id"
    fun record(id: Long) = "record/$id"
    fun edit(id: Long?) = "edit/${id ?: 0}"
    fun matchReview(id: Long) = "moderation/match/$id"
    fun moderation(tab: String = "") = "moderation?tab=$tab"
}

@Composable
fun AppNavigation() {
    val container = (LocalContext.current.applicationContext as TimMoApp).container
    var loggedIn by remember { mutableStateOf(container.authRepository.isLoggedIn) }
    CompositionLocalProvider(LocalImageLoader provides { url -> container.postRepository.imageBytes(url) }) {
        if (!loggedIn) {
            AuthScreen(onLoggedIn = { loggedIn = true })
            return@CompositionLocalProvider
        }
        val nav = rememberNavController()
        val logout = { loggedIn = false }
        val idArg = listOf(navArgument("id") { type = NavType.LongType })
        NavHost(nav, startDestination = Routes.HOME) {
            composable(Routes.HOME) {
                SearchScreen(
                    openPost = { nav.navigate(Routes.post(it)) }, openRecord = { nav.navigate(Routes.record(it)) },
                    createPost = { nav.navigate(Routes.QUICK) }, openNotifications = { nav.navigate(Routes.NOTIFICATIONS) },
                    openModeration = { nav.navigate(Routes.moderation()) }, openProfile = { nav.navigate(Routes.PROFILE) },
                    onSessionExpired = logout,
                )
            }
            composable(Routes.POST, idArg) {
                val id = it.arguments!!.getLong("id")
                PostDetailScreen(id, back = { nav.popBackStack() }, edit = { nav.navigate(Routes.edit(id)) })
            }
            composable(Routes.RECORD, idArg) { RecordDetailScreen(it.arguments!!.getLong("id"), back = { nav.popBackStack() }) }
            composable(Routes.EDIT, idArg) {
                val id = it.arguments!!.getLong("id").takeIf { v -> v > 0 }
                EditPostScreen(id, back = { nav.popBackStack() }, openQuick = { nav.navigate(Routes.QUICK) }) { saved ->
                    nav.popBackStack()
                    if (id == null) nav.navigate(Routes.post(saved))
                }
            }
            composable(Routes.QUICK) {
                QuickPostScreen(back = { nav.popBackStack() }, openFullForm = { nav.navigate(Routes.edit(null)) }) { saved ->
                    nav.popBackStack(Routes.HOME, inclusive = false)
                    nav.navigate(Routes.post(saved))
                }
            }
            composable(Routes.CONTACTS) {
                ContactRequestsScreen(back = { nav.popBackStack() }, openPost = { nav.navigate(Routes.post(it)) },
                    openRecord = { nav.navigate(Routes.record(it)) })
            }
            composable(Routes.NOTIFICATIONS) {
                NotificationsScreen(
                    back = { nav.popBackStack() }, openPost = { nav.navigate(Routes.post(it)) },
                    openMatches = { nav.navigate(Routes.MY_MATCHES) }, openModeration = { tab -> nav.navigate(Routes.moderation(tab)) },
                    openContacts = { nav.navigate(Routes.CONTACTS) },
                )
            }
            composable(Routes.MY_MATCHES) { MyMatchesScreen(back = { nav.popBackStack() }, openPost = { nav.navigate(Routes.post(it)) }) }
            composable(Routes.PROFILE) {
                ProfileScreen(back = { nav.popBackStack() }, openPost = { nav.navigate(Routes.post(it)) }, onLoggedOut = logout)
            }
            composable(Routes.MODERATION, listOf(navArgument("tab") { type = NavType.StringType; defaultValue = "" })) {
                ModerationScreen(
                    back = { nav.popBackStack() }, openPost = { nav.navigate(Routes.post(it)) },
                    openMatch = { nav.navigate(Routes.matchReview(it)) }, openAdmin = { nav.navigate(Routes.ADMIN_USERS) },
                    openDataUpdate = { nav.navigate(Routes.DATA_UPDATE) }, openRecord = { nav.navigate(Routes.record(it)) },
                    initialTab = it.arguments?.getString("tab")?.ifBlank { null },
                )
            }
            composable(Routes.MATCH_REVIEW, idArg) {
                MatchReviewScreen(
                    it.arguments!!.getLong("id"), back = { nav.popBackStack() },
                    openPost = { p -> nav.navigate(Routes.post(p)) }, openRecord = { r -> nav.navigate(Routes.record(r)) },
                )
            }
            composable(Routes.ADMIN_USERS) { AdminUsersScreen(back = { nav.popBackStack() }) }
            composable(Routes.DATA_UPDATE) { DataUpdateScreen(back = { nav.popBackStack() }) }
        }
    }
}
