package vn.timmolietsi.app

import android.app.Application
import vn.timmolietsi.app.di.AppContainer

class TimMoApp : Application() {
    lateinit var container: AppContainer
        private set

    override fun onCreate() {
        super.onCreate()
        container = AppContainer(this)
    }
}
