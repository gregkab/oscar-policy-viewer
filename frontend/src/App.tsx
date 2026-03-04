import { Routes, Route, Link } from 'react-router-dom'
import PolicyList from './pages/PolicyList'
import PolicyDetail from './pages/PolicyDetail'

function App() {
  return (
    <div className="min-h-screen bg-gray-50">
      <header className="bg-white border-b border-gray-200 shadow-sm">
        <div className="max-w-7xl mx-auto px-4 py-4 flex items-center gap-4">
          <Link to="/" className="text-xl font-bold text-gray-900 hover:text-blue-600 transition-colors">
            Oscar Guidelines Explorer
          </Link>
        </div>
      </header>
      <main className="max-w-7xl mx-auto px-4 py-6">
        <Routes>
          <Route path="/" element={<PolicyList />} />
          <Route path="/policy/:id" element={<PolicyDetail />} />
        </Routes>
      </main>
    </div>
  )
}

export default App
