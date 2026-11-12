package vn.timmolietsi.app.presentation.common

import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewmodel.compose.viewModel
import androidx.lifecycle.viewmodel.initializer
import androidx.lifecycle.viewmodel.viewModelFactory
import vn.timmolietsi.app.TimMoApp
import vn.timmolietsi.app.di.AppContainer

/** Lấy ViewModel có phụ thuộc từ [AppContainer]: `val vm = appViewModel { SearchViewModel(it.search) }`. */
@Composable
inline fun <reified VM : ViewModel> appViewModel(key: String? = null, crossinline create: (AppContainer) -> VM): VM {
    val container = (LocalContext.current.applicationContext as TimMoApp).container
    return viewModel(key = key, factory = viewModelFactory { initializer { create(container) } })
}
