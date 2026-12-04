import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import path from 'path'

export default defineConfig({
	plugins: [vue()],
	server: {
		// Bound to the IPv4 loopback, because that is where the browser looks:
		// the /etc/hosts entries this setup documents (`frontend.localhost`,
		// `backend.localhost`) name 127.0.0.1, and Vite's default `localhost`
		// can bind the IPv6 loopback alone, which leaves the page unreachable
		// under the name it is opened by.
		host: '127.0.0.1',
		// Vite's own default. Not 8080 (the CDR), and not 8180 either: the
		// FerroEHR stacks publish their development identity issuer there
		// (see ferroehr-compose.yml), and the two would fight for the port -
		// the page would then answer the issuer's "no routes found".
		port: 5173,
		fs: {
			// The form editor reads the openEHR common terminology from the
			// repository's terminology/ folder, which sits above this frontend
			// project: without this the dev server refuses to serve the file.
			allow: [path.resolve(__dirname, '..')],
		},
	},
	base: '/',
	resolve: {
		alias: {
			'@': path.resolve(__dirname, 'src'), // <--- critical
		},
	},
})
