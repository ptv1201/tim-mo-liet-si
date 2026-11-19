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
import androidx.compose.ui.graphics.Color
import vn.timmolietsi.app.presentation.app.AppGate
import vn.timmolietsi.app.presentation.navigation.AppNavigation

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        enableEdgeToEdge()
        setContent { AppTheme { AppGate { AppNavigation() } } }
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
