package vn.timmolietsi.app.presentation.auth

import vn.timmolietsi.app.domain.model.ProviderRole
import vn.timmolietsi.app.domain.repository.AuthRepository
import vn.timmolietsi.app.domain.usecase.LoginUseCase
import vn.timmolietsi.app.domain.usecase.RegisterUseCase
import vn.timmolietsi.app.presentation.common.MviViewModel

data class AuthState(
    val registerMode: Boolean = false,
    val email: String = "",
    val password: String = "",
    val displayName: String = "",
    val role: ProviderRole = ProviderRole.RELATIVE,
    val acceptTerms: Boolean = false,
    val loading: Boolean = false,
    val error: String? = null,
    val serverUrl: String = "",
) {
    val canSubmit get() = !loading && email.isNotBlank() && password.isNotBlank() &&
        (!registerMode || (displayName.isNotBlank() && acceptTerms))
}

sealed interface AuthAction {
    data object ToggleMode : AuthAction
    data class Email(val v: String) : AuthAction
    data class Password(val v: String) : AuthAction
    data class DisplayName(val v: String) : AuthAction
    data class Role(val v: ProviderRole) : AuthAction
    data class AcceptTerms(val v: Boolean) : AuthAction
    data object Submit : AuthAction
    data class SaveServerUrl(val v: String) : AuthAction
}

sealed interface AuthEffect {
    data object LoggedIn : AuthEffect
}

class AuthViewModel(
    private val login: LoginUseCase,
    private val register: RegisterUseCase,
    private val auth: AuthRepository,
) : MviViewModel<AuthState, AuthAction, AuthEffect>(AuthState(serverUrl = auth.serverUrl)) {

    override fun onAction(action: AuthAction) {
        when (action) {
            AuthAction.ToggleMode -> setState { copy(registerMode = !registerMode, error = null) }
            is AuthAction.Email -> setState { copy(email = action.v.trim()) }
            is AuthAction.Password -> setState { copy(password = action.v) }
            is AuthAction.DisplayName -> setState { copy(displayName = action.v) }
            is AuthAction.Role -> setState { copy(role = action.v) }
            is AuthAction.AcceptTerms -> setState { copy(acceptTerms = action.v) }
            is AuthAction.SaveServerUrl -> {
                auth.serverUrl = action.v
                setState { copy(serverUrl = auth.serverUrl) }
            }
            AuthAction.Submit -> submit()
        }
    }

    private fun submit() {
        val s = currentState
        setState { copy(loading = true, error = null) }
        launch(onError = { e -> setState { copy(loading = false, error = e.message) } }) {
            if (s.registerMode) register(s.email, s.password, s.displayName, s.role, s.acceptTerms)
            else login(s.email, s.password)
            setState { copy(loading = false) }
            emit(AuthEffect.LoggedIn)
        }
    }
}
