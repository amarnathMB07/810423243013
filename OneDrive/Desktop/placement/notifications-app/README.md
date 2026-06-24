# Notifications App 📬

A modern React application that authenticates with a real backend API, fetches, filters, and displays notifications with Material UI. Built with Vite for fast development and production builds.

## Features

✅ **User Authentication** - Registers user and gets auth token from backend
✅ **API Integration** - Fetches notifications from real evaluation service API
✅ **Token Management** - Automatically stores and uses auth tokens
✅ **Responsive Design** - Works seamlessly on mobile, tablet, and desktop
✅ **Filter & Search** - Search notifications by title
✅ **Priority Notifications** - Highlight and filter priority notifications
✅ **View Status** - Distinguish between viewed and new notifications
✅ **Limit Display** - Show only top N notifications
✅ **Error Handling** - Comprehensive error handling with user feedback
✅ **Material UI** - Built entirely with Material UI components
✅ **Smooth Interactions** - Hover effects and smooth transitions

## Tech Stack

- **React 18** - UI library
- **Vite** - Build tool & dev server
- **Material UI (MUI)** - Component library
- **Axios** - HTTP client for API calls with interceptors
- **Emotion** - CSS-in-JS styling

## Project Structure

```
src/
├── components/
│   ├── NotificationCard.jsx      # Individual notification card component
│   └── NotificationFilter.jsx    # Filter and search component
├── pages/
│   └── Notifications.jsx         # Main notifications page with logic
├── services/
│   └── api.js                    # API integration & authentication
├── App.jsx                       # Main app component
├── main.jsx                      # Entry point
├── index.css                     # Global styles
└── App.css                       # App styles
```

## Installation

```bash
# Install dependencies
npm install

# Start development server
npm run dev

# Build for production
npm run build

# Preview production build
npm run preview
```

## Development

The app runs on `http://localhost:5173/` by default.

## API Integration

The app connects to: `http://4.224.186.213/evaluation-service`

### Authentication Flow:

1. **Registration** (automatic on first load)
   ```
   POST /register
   {
     "email": "amarnathmb.com",
     "name": "Amarnath MB",
     "rollNo": "810423243032",
     "accessCode": "QWJuFf",
     "mobileNo": "9778552209"
   }
   → Returns: { "token": "..." }
   ```

2. **Token Storage** - Saved to localStorage
3. **Authorization** - Sent with all API requests
   ```
   Authorization: Bearer TOKEN
   ```

4. **Fetch Notifications**
   ```
   GET /notifications (with auth token)
   → Returns: [ { id, title, description, priority, ... } ]
   ```

### Features:
- **Auto-registration** - Registers user automatically on first load
- **Token caching** - Stores token in localStorage for future visits
- **Auto-retry** - Tries multiple endpoints if one fails
- **Error handling** - Graceful fallback with user-friendly messages

## Components Overview

### NotificationCard
Displays individual notifications with:
- Title and description
- Priority badge (if priority)
- Viewed/New status chip
- Click to mark as viewed
- Hover effects

### NotificationFilter
Provides filtering options:
- Search by title
- Show top N notifications
- Filter priority only toggle
- Reset filters button

### Notifications Page
Main page component that:
- Registers user and gets token automatically
- Manages state (notifications, filters, loading, auth)
- Applies all filters and search
- Shows loading state during auth and fetch
- Handles and displays errors
- Logout functionality

## React Concepts Used

### Hooks
- **useState()** - Manage component state (notifications, filters, loading, errors)
- **useEffect()** - Fetch data on component mount and apply filters

### Array Methods
- **map()** - Transform API data and render notifications
- **filter()** - Filter by priority, search term
- **slice()** - Limit notifications to top N

### Conditional Rendering
- Show loading spinner while authenticating
- Show error alert if auth/fetch fails
- Show empty state if no notifications found
- Logout button in header

### Props
- Pass notification data to NotificationCard
- Pass filter handlers to NotificationFilter

### API/HTTP Concepts
- **Axios interceptors** - Auto-add token to requests
- **Headers** - Send authorization tokens
- **Error handling** - Try-catch blocks
- **Response transformation** - Convert API format to app format

## Authentication Concepts Covered

### For Interview:
1. **User Registration** - Send credentials to get token
2. **Token Storage** - Save token in localStorage
3. **Token Usage** - Send token with each request
4. **Error Handling** - Handle failed authentication
5. **Automatic Auth** - Redirect/auto-register on first load

### Security Notes:
- Token stored in localStorage (should use httpOnly cookies in production)
- User credentials hardcoded (for demo - should come from user input in production)
- CORS configured on backend

## Error Handling

The app implements comprehensive error handling:
- Try-catch blocks in API calls
- User-friendly error messages
- Error state management
- Graceful fallback UI
- Detailed console logging for debugging

## Responsive Design

The app uses Material UI's responsive Grid system:
- **xs={12}** - Full width on mobile
- **sm={6}** - Half width on tablets
- **md={4}** - Third width on desktop

## Interview Preparation Notes

### Common Interview Questions Covered

1. **What is useState()?** - Multiple state variables for complex state
2. **What is useEffect()?** - Fetch data and apply filters
3. **How to fetch data in React?** - useEffect + axios
4. **How to handle authentication?** - Token storage + axios interceptors
5. **How to filter array?** - filter() method
6. **How to show top N items?** - slice(0, n)
7. **How to handle errors?** - Try-catch + error state
8. **How to pass data between components?** - Props + callbacks

### Key Concepts

- **API Integration** - Fetching from real backend
- **State Management** - Complex state with multiple variables
- **Authentication** - Token-based authentication flow
- **Filtering** - Multi-criteria filtering
- **Error Handling** - Proper error management
- **HTTP Headers** - Sending authorization tokens
- **localStorage** - Client-side token persistence
- **Axios Interceptors** - Auto-inject tokens

## What's Different From Basic Version

- ✅ Real backend API instead of mock data
- ✅ User authentication with tokens
- ✅ localStorage for token persistence
- ✅ Axios interceptors for auto-authentication
- ✅ Dynamic endpoint discovery (tries multiple endpoints)
- ✅ Production-ready error handling
- ✅ Logout functionality

## Future Enhancements

- Use httpOnly cookies for token storage (more secure)
- Add refresh token mechanism
- Implement token expiration handling
- Add login page (instead of auto-register)
- Add notification actions (delete, archive, reply)
- Implement real-time notifications with WebSockets
- Add pagination for better performance
- Add dark mode toggle
- Implement local storage for notification history

## Testing Endpoints in Postman

### Register Endpoint
```
POST http://4.224.186.213/evaluation-service/register
Headers: Content-Type: application/json
Body: {
  "email": "amarnathmb.com",
  "name": "Amarnath MB",
  "rollNo": "810423243032",
  "accessCode": "QWJuFf",
  "mobileNo": "9778552209"
}
```

### Get Notifications Endpoint
```
GET http://4.224.186.213/evaluation-service/notifications
Headers: 
  - Authorization: Bearer YOUR_TOKEN
  - Content-Type: application/json
```

## License

MIT


