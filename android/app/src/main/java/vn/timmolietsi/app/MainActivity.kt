package vn.timmolietsi.app

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.activity.enableEdgeToEdge
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue
import androidx.compose.ui.graphics.Color
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import vn.timmolietsi.app.data.Api
import vn.timmolietsi.app.data.Session
import vn.timmolietsi.app.ui.AuthScreen
import vn.timmolietsi.app.ui.EditPostScreen
import vn.timmolietsi.app.ui.FeedScreen
import vn.timmolietsi.app.ui.MatchesScreen
import vn.timmolietsi.app.ui.NotificationsScreen
import vn.timmolietsi.app.ui.PostDetailScreen
import vn.timmolietsi.app.ui.ProfileScreen

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        val session = Session(applicationContext)
        val api = Api(session)
        setContent { AppTheme { App(api, session) } }
    }
}

private val Brand = Color(0xFF8B1E1E)

@Composable
fun AppTheme(content: @Composable () -> Unit) {
    val scheme = if (isSystemInDarkTheme()) {
        darkColorScheme(primary = Color(0xFFE8A39B), secondary = Color(0xFFE2C38A))
    } else {
        lightColorScheme(primary = Brand, secondary = Color(0xFF8A6A1F))
    }
    MaterialTheme(colorScheme = scheme, content = content)
}

@Composable
fun App(api: Api, session: Session) {
    var loggedIn by remember { mutableStateOf(session.token != null) }
    if (!loggedIn) {
        AuthScreen(api) { loggedIn = true }
        return
    }
    val nav = rememberNavController()
    val onLoggedOut = { loggedIn = false }
    NavHost(nav, startDestination = "feed") {
        composable("feed") {
            FeedScreen(
                api,
                openPost = { nav.navigate("post/$it") },
                createPost = { nav.navigate("edit/0") },
                openNotifications = { nav.navigate("notifications") },
                openProfile = { nav.navigate("profile") },
                onAuthError = onLoggedOut,
            )
        }
        composable("post/{id}", arguments = listOf(navArgument("id") { type = NavType.LongType })) {
            val id = it.arguments!!.getLong("id")
            PostDetailScreen(api, id, back = { nav.popBackStack() }, edit = { nav.navigate("edit/$id") })
        }
        composable("edit/{id}", arguments = listOf(navArgument("id") { type = NavType.LongType })) {
            val id = it.arguments!!.getLong("id")
            EditPostScreen(api, id.takeIf { v -> v > 0 }, back = { nav.popBackStack() }) { saved ->
                nav.popBackStack()
                if (id == 0L) nav.navigate("post/$saved")
            }
        }
        composable("notifications") {
            NotificationsScreen(
                api, back = { nav.popBackStack() },
                openPost = { nav.navigate("post/$it") }, openMatches = { nav.navigate("matches") },
            )
        }
        composable("matches") { MatchesScreen(api, back = { nav.popBackStack() }, openPost = { nav.navigate("post/$it") }) }
        composable("profile") {
            ProfileScreen(api, back = { nav.popBackStack() }, openPost = { nav.navigate("post/$it") }, onLoggedOut = onLoggedOut)
        }
    }
}
