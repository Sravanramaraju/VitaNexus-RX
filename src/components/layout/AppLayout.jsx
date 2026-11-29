import { Outlet, useMatch } from 'react-router-dom'
import BottomNav from './BottomNav'
import Header from './Header'
import PatientContextBar from './PatientContextBar'
import Sidebar from './Sidebar'

export default function AppLayout() {
  const patientRecordMatch = useMatch('/patients/:patientId')
  const nestedPatientRecordMatch = useMatch('/patients/:patientId/*')
  const isRecord = Boolean(patientRecordMatch || nestedPatientRecordMatch)
  return <div className="min-h-screen overflow-x-hidden bg-background text-text dark:bg-slate-900 dark:text-slate-50"><Header />{isRecord && <PatientContextBar />}<Sidebar />
    <main className={`min-h-screen min-w-0 px-4 pb-24 md:pl-72 md:pr-8 md:pb-8 ${isRecord ? 'pt-36' : 'pt-24'}`}><Outlet /></main><BottomNav />
  </div>
}
