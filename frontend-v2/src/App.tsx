import { lazy, Suspense } from 'react'
import { BrowserRouter, Navigate, Outlet, Route, Routes } from 'react-router-dom'
import { AuthProvider, useAuth } from './lib/auth'
import { Huesos, UIProvider } from './components/ui'
import { Marco } from './components/Marco'
import { ClubMarco, SoloAdmin } from './components/Club'
import * as Acceso from './pages/Acceso'
import Clubes from './pages/Clubes'
import Inicio from './pages/Inicio'
import Canales from './pages/Canales'
import Eventos, { EventoDetalle, EventoForm } from './pages/Eventos'
import Tareas, { Ranking, TareaDetalle, TareaForm } from './pages/Tareas'
import Noticias, { NoticiaDetalle, NoticiaForm } from './pages/Noticias'
import Mas from './pages/Mas'
import Socios from './pages/Socios'
import Tienda, { TiendaAdmin } from './pages/Tienda'
import Perfil from './pages/Perfil'

const Invitado = lazy(() => import('./pages/Invitado'))
const Documentos = lazy(() => import('./pages/Documentos'))
const Chat = lazy(() => import('./pages/Chat'))
const Premios = lazy(() => import('./pages/Premios'))
const Config = lazy(() => import('./pages/Config'))
const Webcams = lazy(() => import('./pages/Webcams'))
const Alertas = lazy(() => import('./pages/Alertas'))
const Autorizar = lazy(() => import('./pages/Autorizar'))

const Privada = () => useAuth().usuario ? <Marco><Suspense fallback={<Huesos />}><Outlet /></Suspense></Marco> : <Navigate to="/auth/login" replace />

/* Las rutas coinciden con las del frontal clásico: los enlaces de emails y QR valen en ambos. */
export default function App() {
  return (
    <AuthProvider><UIProvider><BrowserRouter>
      <Routes>
        <Route path="/invitado/:tokenQr" element={<Suspense fallback={null}><Invitado /></Suspense>} />
        <Route path="/autorizar" element={<Suspense fallback={null}><Autorizar /></Suspense>} />
        <Route path="/auth/login" element={<Acceso.Login />} />
        <Route path="/auth/registro" element={<Acceso.Registro />} />
        <Route path="/auth/setup-inicial" element={<Acceso.PrimerAcceso />} />
        <Route path="/auth/aceptar-invitacion" element={<Acceso.Invitacion />} />
        <Route path="/auth/google/callback" element={<Acceso.Google />} />
        <Route path="/auth/recuperar-contrasena" element={<Acceso.Recuperar />} />
        <Route path="/auth/reset-contrasena" element={<Acceso.Restablecer />} />
        <Route element={<Privada />}>
          <Route path="/" element={<Clubes />} />
          <Route path="/perfil" element={<Perfil />} />
          <Route path="/perfil/documentacion" element={<Documentos />} />
          <Route path="/configuracion" element={<Navigate to="/perfil" replace />} />
          <Route path="/clubes/:clubId" element={<ClubMarco />}>
            <Route index element={<Inicio />} />
            <Route path="canales" element={<Canales />} />
            <Route path="eventos" element={<Eventos />} />
            <Route path="eventos/:id" element={<EventoDetalle />} />
            <Route path="tareas" element={<Tareas />} />
            <Route path="tareas/:id" element={<TareaDetalle />} />
            <Route path="ranking" element={<Ranking />} />
            <Route path="mas" element={<Mas />} />
            <Route path="miembros" element={<Socios />} />
            <Route path="webcams" element={<Webcams />} />
            <Route path="noticias" element={<Noticias />} />
            <Route path="noticias/:id" element={<NoticiaDetalle />} />
            <Route path="productos" element={<Tienda />} />
            <Route path="documentacion" element={<Documentos />} />
            <Route path="asistente" element={<Chat />} />
            <Route element={<SoloAdmin />}>
              <Route path="eventos/crear" element={<EventoForm />} />
              <Route path="eventos/:id/editar" element={<EventoForm />} />
              <Route path="tareas/crear" element={<TareaForm />} />
              <Route path="tareas/:id/editar" element={<TareaForm />} />
              <Route path="noticias/crear" element={<NoticiaForm />} />
              <Route path="noticias/:id/editar" element={<NoticiaForm />} />
              <Route path="productos/admin" element={<TiendaAdmin />} />
              <Route path="alertas" element={<Alertas />} />
              <Route path="premios" element={<Premios />} />
              <Route path="editar" element={<Config />} />
            </Route>
          </Route>
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </BrowserRouter></UIProvider></AuthProvider>
  )
}
