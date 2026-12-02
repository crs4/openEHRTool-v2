<template>
  <div class="login-container">
    <div class="login-form">
      <img src="@/assets/logo.svg" alt="Logo" class="logo" />
      <form @submit.prevent="handleLogin">
        <div class="input-group">
          <label for="username">Username:</label>
          <input type="text" v-model="username" id="username" required />
        </div>
        <div class="input-group">
          <label for="password">Password:</label>
          <input type="password" v-model="password" id="password" required />
        </div>
        <div class="input-group">
          <label for="platform">Platform:</label>
          <select v-model="platform" id="platform" required>
            <option value="ehrbase">EHRbase</option>
            <option value="ferroehr">FerroEHR</option>
          </select>
        </div>
        <div class="input-group">
          <label for="url">Server URL:</label>
          <input type="url" v-model="url" id="url" required :placeholder="urlPlaceholder" />
        </div>
        <button type="submit" :disabled="isLoggingIn">{{ isLoggingIn ? 'Logging in...' : 'Login' }}</button>
        <p v-if="errorMessage" class="error-message">{{ errorMessage }}</p>
      </form>
    </div>
  </div>
</template>

<script>
import { ref, computed } from 'vue';
import axios from 'axios';
import { useRouter } from 'vue-router';
import { BACKEND_HOST } from '@/config';
import { saveSession } from '@/auth';

export default {
  name: 'LoginPage',
  setup() {
    const username = ref('');
    const password = ref('');
    const url = ref('');
    const platform = ref('ehrbase');
    const errorMessage = ref('');
    const isLoggingIn = ref(false);
    const router = useRouter();
    console.log('LoginPage component initialized');
    console.log('BACKEND_HOST:', `${BACKEND_HOST}`);

    // the URL placeholder follows the selected platform: both servers are
    // reached at their root path, the backend appends rest/openehr/v1/
    const urlPlaceholder = computed(() =>
      platform.value === 'ferroehr'
        ? 'http://ferroehr:8080/ferroehr/'
        : 'http://ehrbase:8080/ehrbase/'
    );

    const handleLogin = async () => {
      errorMessage.value = ''; // Reset error message
      if (isLoggingIn.value) {
        return; // avoid double submissions
      }
      isLoggingIn.value = true;

      try {
        const response = await axios.post(`http://${BACKEND_HOST}/auth/login`, {
          username: username.value,
          password: password.value,
          url: url.value,
          platform: platform.value,
        });

        // If login is successful, redirect to another page
        if (response.status === 200 && response.data.token) {
          // Store auth token, username and the platform of the session
          saveSession(response.data.token, username.value, response.data.platform || platform.value);
          router.push({ name: 'home' }); // Navigate to dashboard
        }
      } catch (error) {
        console.error('Login request failed:', error);
        if (error.response) {
          if (error.response.status === 401) {
            errorMessage.value = 'Invalid credentials: username, password or server URL are incorrect.';
          } else if (error.response.status >= 500) {
            errorMessage.value = 'The openEHRTool server reported an error. Please try again later.';
          } else {
            // 400/422 carry a detail that says what is wrong with the URL or
            // the server (typo in the host, server not reachable, …), so show it.
            const detail = error.response.data && error.response.data.detail;
            errorMessage.value = typeof detail === 'string' && detail
              ? detail
              : `Login rejected by the server (HTTP ${error.response.status}).`;
          }
        } else {
          // No response at all: the backend is down, the URL in src/config.js is
          // wrong, or the browser blocked the call (CORS: this page's origin is
          // not in the backend's CORS_ORIGINS).
          errorMessage.value =
            `Cannot reach the openEHRTool server at ${BACKEND_HOST}. ` +
            'Check that it is running and that this page\'s address is allowed by its CORS_ORIGINS.';
        }
      } finally {
        isLoggingIn.value = false;
      }
    };

    return {
      username,
      password,
      url,
      platform,
      urlPlaceholder,
      errorMessage,
      isLoggingIn,
      handleLogin,
    };
  },
};
</script>

<style scoped>
.login-container {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 100vh;
  background-color: #f4f4f4;
}

.login-form {
  background-color: white;
  padding: 2rem;
  border-radius: 8px;
  box-shadow: 0 4px 8px rgba(0, 0, 0, 0.1);
  width: 300px;
  text-align: center;
}

.logo {
  width: 100px;
  margin-bottom: 1rem;
}

.input-group {
  margin-bottom: 1rem;
}

input {
  width: 100%;
  padding: 0.8rem;
  margin-top: 0.5rem;
  border: 1px solid #ddd;
  border-radius: 4px;
}

button {
  width: 100%;
  padding: 0.8rem;
  background-color: #4CAF50;
  color: white;
  border: none;
  border-radius: 4px;
  cursor: pointer;
  margin-top: 1rem;
}

button:hover {
  background-color: #45a049;
}

.error-message {
  color: red;
  font-size: 0.9rem;
  margin-top: 1rem;
}
</style>
