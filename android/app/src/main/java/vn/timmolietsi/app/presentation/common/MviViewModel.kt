package vn.timmolietsi.app.presentation.common

import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Job
import kotlinx.coroutines.channels.Channel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.receiveAsFlow
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import vn.timmolietsi.app.domain.DomainException

/**
 * Nền MVVM theo luồng một chiều (MVI):
 *  - UI gửi [A] (Action / Intent) qua [onAction]
 *  - ViewModel xử lý, cập nhật [S] (State bất biến) qua [setState]; UI chỉ vẽ lại theo state
 *  - Sự kiện một lần (điều hướng, thông báo ngắn) đi qua [effects] dạng [E]
 */
abstract class MviViewModel<S, A, E>(initial: S) : ViewModel() {
    private val _state = MutableStateFlow(initial)
    val state: StateFlow<S> = _state.asStateFlow()

    private val _effects = Channel<E>(Channel.BUFFERED)
    val effects = _effects.receiveAsFlow()

    protected val currentState: S get() = _state.value

    abstract fun onAction(action: A)

    protected fun setState(reduce: S.() -> S) = _state.update(reduce)

    protected fun emit(effect: E) {
        viewModelScope.launch { _effects.send(effect) }
    }

    /** Chạy tác vụ bất đồng bộ; lỗi được chuyển thành thông điệp cho [onError]. */
    protected fun launch(onError: (DomainException) -> Unit = {}, block: suspend () -> Unit): Job =
        viewModelScope.launch {
            try {
                block()
            } catch (e: DomainException) {
                onError(e)
            } catch (e: kotlinx.coroutines.CancellationException) {
                throw e
            } catch (e: Exception) {
                onError(DomainException(e.message ?: "Đã có lỗi xảy ra."))
            }
        }
}

/** Sự kiện chung hay dùng. */
sealed interface CommonEffect {
    data class Toast(val message: String) : CommonEffect
    data object SessionExpired : CommonEffect
}
