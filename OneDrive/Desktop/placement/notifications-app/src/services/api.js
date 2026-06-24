import axios from 'axios';

const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL || 'http://4.224.186.213/evaluation-service';

// User credentials
const USER_CREDENTIALS = {
  email: import.meta.env.VITE_USER_EMAIL || 'amarnathmb@gmail.com',
  name: import.meta.env.VITE_USER_NAME || 'Amarnath MB',
  rollNo: import.meta.env.VITE_USER_ROLL_NO || '810423243032',
  accessCode: import.meta.env.VITE_USER_ACCESS_CODE || 'QWJuFf',
  mobileNo: import.meta.env.VITE_USER_MOBILE_NO || '9778552209',
  githubUsername: import.meta.env.VITE_GITHUB_USERNAME || 'amarnathMB07'
};

// Create axios instance with token support
const apiClient = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json'
  }
});

// Add token to requests if available
apiClient.interceptors.request.use(config => {
  const token = localStorage.getItem('authToken');
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

// Register and get token
export const registerUser = async () => {
  try {
    console.log('Registering user...');
    const response = await axios.post(`${API_BASE_URL}/register`, USER_CREDENTIALS, {
      headers: { 'Content-Type': 'application/json' }
    });
    
    console.log('Registration response:', response.data);
    
    // Extract token from response
    const token = response.data.token || response.data.accessToken || response.data.data?.token;
    
    if (token) {
      localStorage.setItem('authToken', token);
      console.log('Token saved:', token);
      return token;
    }
    
    throw new Error('No token in response');
  } catch (error) {
    const backendMessage =
      error.response?.data?.message ||
      error.response?.data?.error ||
      JSON.stringify(error.response?.data);
    console.error('Registration error:', backendMessage || error.message);
    throw new Error(
      `Registration failed: ${backendMessage || error.message}`
    );
  }
};

// Fetch notifications from real API
export const fetchNotifications = async () => {
  try {
    // First, check if we have a token, if not register
    let token = localStorage.getItem('authToken');
    if (!token) {
      console.log('No token found, registering...');
      token = await registerUser();
    }

    console.log('Fetching notifications with token...');
    
    // Try different possible endpoints
    let response;
    try {
      response = await apiClient.get('/notifications');
    } catch (e1) {
      try {
        response = await apiClient.get('/user/notifications');
      } catch (e2) {
        response = await apiClient.get('/posts');
      }
    }

    console.log('Notifications response:', response.data);
    
    // Handle different response formats
    let notifications = Array.isArray(response.data) 
      ? response.data 
      : response.data.data || response.data.notifications || [];

    // Transform to notification format if needed
    return notifications.map((item, index) => ({
      id: item.id || index + 1,
      title: item.title || item.subject || 'Notification',
      description: item.description || item.body || item.message || '',
      priority: item.priority || (index % 2 === 0),
      viewed: item.viewed || false,
      timestamp: item.timestamp || item.createdAt || new Date().toISOString(),
      ...item // Include all original fields
    }));
  } catch (error) {
    console.error('Error fetching notifications:', error);
    throw new Error(`Failed to fetch notifications: ${error.message}`);
  }
};

// Clear token on logout
export const logout = () => {
  localStorage.removeItem('authToken');
};
