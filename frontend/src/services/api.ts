import axios from 'axios';
import { auth } from '../firebase';
const api = axios.create({ baseURL: import.meta.env.VITE_API_URL || 'http://localhost:8000/api', timeout: 120000 });
api.interceptors.request.use(async config => {
  const user = auth.currentUser;
  if (user) config.headers.Authorization = `Bearer ${await user.getIdToken()}`;
  return config;
});
export default api;
