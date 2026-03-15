import PocketBase from 'pocketbase'

/** Instância PocketBase SDK passando pelo proxy do Vite para evitar CORS */
const pb = new PocketBase('/pb')

// Desabilita auto-cancellation para evitar conflitos com React 19 Strict Mode
pb.autoCancellation(false)

export default pb
