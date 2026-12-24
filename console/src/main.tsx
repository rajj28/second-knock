import '@fontsource-variable/anek-latin'
import '@fontsource-variable/anek-devanagari'
import '@fontsource-variable/anek-tamil'
import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Route, Routes } from 'react-router-dom'
import Brands from './pages/Brands'
import Desk from './pages/Desk'
import List from './pages/List'
import Parcel from './pages/Parcel'
import Results from './pages/Results'
import Try from './pages/Try'
import { Fallback } from './ui'
import './styles.css'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <Fallback><BrowserRouter>
      <Routes>
        <Route path="/" element={<Try />} />
        <Route path="/desk" element={<Desk />}>
          <Route index element={<List />} />
          <Route path="parcel/:conversationId" element={<Parcel />} />
          <Route path="results" element={<Results />} />
          <Route path="brands" element={<Brands />} />
        </Route>
        <Route path="*" element={<Try />} />
      </Routes>
    </BrowserRouter></Fallback>
  </StrictMode>,
)
