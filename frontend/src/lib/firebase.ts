import { initializeApp } from 'firebase/app'
import { getAnalytics, isSupported, type Analytics } from 'firebase/analytics'

const firebaseConfig = {
  apiKey: 'AIzaSyDn6uhj1SHVYuiNtQWj20O72m0ydWtpPdg',
  authDomain: 'backlink-doc.firebaseapp.com',
  projectId: 'backlink-doc',
  storageBucket: 'backlink-doc.firebasestorage.app',
  messagingSenderId: '212034093836',
  appId: '1:212034093836:web:e2513a1e1f61b2a34aff29',
  measurementId: 'G-4M2FMQ5JS3',
}

export const firebaseApp = initializeApp(firebaseConfig)

export let analytics: Analytics | null = null
if (typeof window !== 'undefined') {
  isSupported()
    .then((supported) => {
      if (supported) {
        analytics = getAnalytics(firebaseApp)
      }
    })
    .catch(() => {
      analytics = null
    })
}
