# HttpOnly Cookies Migration Guide

## Overview

The application has been migrated from **localStorage-based tokens** (XSS vulnerable) to **HttpOnly cookies** (secure by default).

**Status:** ✅ Backend completely migrated | 🟡 Frontend partially migrated

---

## What Changed?

### Backend (✅ COMPLETE)

**Login Endpoint (`/login/token`)**
- ✅ Token is now returned in HttpOnly cookie
- ✅ Also returns token in response body (backward compatibility)
- ✅ Cookie is Secure (HTTPS only in production), HttpOnly (no JS access), SameSite=lax (CSRF protection)

**New Endpoints**
- ✅ `GET /login/logout` - Clears authentication cookie

**Authentication (`dependencies.py`)**
- ✅ Supports both header (Bearer token) and cookie (HttpOnly)
- ✅ Priority: Cookie > Header (for backward compatibility)
- ✅ Automatically extracts token from cookie OR Authorization header

---

## Frontend Migration

### Before (localStorage - ❌ INSECURE)

```typescript
// Old way - token in localStorage
const token = localStorage.getItem('token');
const response = await fetch('/api/endpoint', {
    headers: {
        'Authorization': `Bearer ${token}`
    }
});
```

**Problems:**
- 🔴 Token accessible to JavaScript (XSS vulnerable)
- 🔴 Manual token management
- 🔴 Token persists across browser sessions

---

### After (HttpOnly Cookie - ✅ SECURE)

```typescript
// New way - token in HttpOnly cookie
import { useAuthFetch } from '@/hooks/useAuthFetch';

export function MyComponent() {
    const authFetch = useAuthFetch();
    
    const fetchData = async () => {
        // No token handling needed - cookie is sent automatically
        const result = await authFetch<DataType>('/api/endpoint', {
            method: 'POST',
            body: JSON.stringify(data)
        });
        
        if (result.success) {
            console.log(result.data);
        } else {
            console.error(result.error);
        }
    };
}
```

**Benefits:**
- ✅ Token NOT accessible to JavaScript (XSS protection)
- ✅ Automatic cookie management
- ✅ Browser handles expiration automatically
- ✅ Secure transmission (HTTPS only)

---

## Step-by-Step Migration

### Step 1: Update Login Component

**Before:**
```typescript
const response = await fetch(`${API_BASE_URL}/login/token`, {
    method: 'POST',
    body: formData
});
const data = await response.json();
localStorage.setItem('token', data.access_token);  // ❌ OLD
```

**After:**
```typescript
const response = await fetch(`${API_BASE_URL}/login/token`, {
    method: 'POST',
    body: formData,
    credentials: 'include'  // ✅ ENABLE COOKIE HANDLING
});
// Token is automatically in HttpOnly cookie - no need to store it!
```

---

### Step 2: Update All API Calls

Replace all manual fetch calls with `useAuthFetch` hook:

**Before:**
```typescript
const token = localStorage.getItem('token');
const response = await fetch('/api/users/me', {
    headers: {
        'Authorization': `Bearer ${token}`
    }
});
```

**After:**
```typescript
import { useAuthFetch } from '@/hooks/useAuthFetch';

export function MyComponent() {
    const authFetch = useAuthFetch();
    
    useEffect(() => {
        const fetchUser = async () => {
            const result = await authFetch('/api/users/me');
            if (result.success) {
                setUser(result.data);
            }
        };
        fetchUser();
    }, [authFetch]);
}
```

---

### Step 3: Remove localStorage Token Usage

Delete all instances of:
```typescript
// ❌ DELETE THESE
localStorage.getItem('token')
localStorage.setItem('token', ...)
localStorage.removeItem('token')
```

**Find & Replace:**
```
// Search for these patterns
localStorage.getItem('token')
localStorage.setItem('token'
localStorage.removeItem('token')
```

---

### Step 4: Add Logout Handler

**Before:**
```typescript
const logout = () => {
    localStorage.removeItem('token');
    router.push('/login');
};
```

**After:**
```typescript
const logout = async () => {
    // Call the logout endpoint to clear the cookie
    const authFetch = useAuthFetch();
    await authFetch('/login/logout', { method: 'GET' });
    
    // Redirect to login (cookie is automatically cleared)
    router.push('/sign-in');
};
```

---

## Files That Need Updates

### High Priority (Security Critical)
- [ ] `reactapp/components/auth/LoginForm.tsx` - Use credentials: 'include'
- [ ] `reactapp/components/user/UserContext.tsx` - Remove localStorage refs
- [ ] `reactapp/components/prompt/PromptForm.tsx` - Use useAuthFetch
- [ ] `reactapp/components/settings/dashboard/user_import_csv.tsx` - Use useAuthFetch
- [ ] `reactapp/components/datacleaning/datacleaningprogress.tsx` - Use useAuthFetch

### Medium Priority
- [ ] All components doing direct fetch calls
- [ ] Any component accessing `localStorage.getItem('token')`

### Files Updated ✅
- ✅ `reactapp/hooks/useAuthFetch.ts` - Now uses credentials: 'include'
- ✅ `fastApiProject/app/api/endpoints/login.py` - Returns HttpOnly cookie
- ✅ `fastApiProject/app/api/dependencies.py` - Reads from cookie OR header

---

## Configuration

### Environment Variables

No changes needed - CORS already configured properly:

```bash
# CORS allows credentials (needed for cookies)
# This was already set correctly
ALLOWED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
```

### Production Considerations

For **HTTPS-only production**, the cookie settings are:

```python
# In login.py - automatically set based on environment
response.set_cookie(
    key="access_token",
    value=access_token,
    secure=True,        # 🔒 HTTPS only in production
    httponly=True,      # 🔒 No JavaScript access
    samesite="lax",     # 🔒 CSRF protection
)
```

**Action Required:**
- [ ] Set `secure=True` in production (enforce HTTPS)
- [ ] Verify HTTPS is enabled on production domain
- [ ] Test cookies work with exact domain name

---

## Testing Checklist

### Backend Testing
```bash
# Test login returns cookie
curl -i -X POST http://localhost:8002/login/token \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=user@example.com&password=password123" \
  --cookie-jar cookies.txt

# Cookie should appear in response headers:
# Set-Cookie: access_token=...; HttpOnly; Path=/; SameSite=lax

# Test protected endpoint with cookie
curl -i http://localhost:8002/users/me \
  --cookie cookies.txt

# Response should return user data (200 OK)
```

### Frontend Testing
```typescript
// 1. Open DevTools > Application > Cookies
// 2. Login
// 3. Verify "access_token" cookie is present
// 4. Verify it's marked as "HttpOnly" and "Secure" (production)
// 5. Verify it's NOT accessible in Console:
//    console.log(document.cookie)  // Should be empty
```

### API Testing with Postman
1. Set request to: `POST /login/token`
2. In Tests tab, check that cookie is set:
   ```javascript
   pm.test("Cookie is set", function() {
       pm.response.headers.has("Set-Cookie");
   });
   ```
3. Subsequent requests automatically include cookie

---

## Common Issues & Solutions

### Issue: "Unauthorized" after login
**Cause:** Frontend not sending cookies
**Solution:** Ensure all fetch calls have `credentials: 'include'`

### Issue: Cookie appears but not sent to API
**Cause:** CORS not configured for credentials
**Solution:** Verify `Allow-Credentials: True` in CORS middleware ✅ (already done)

### Issue: "CORS error" when sending credentials
**Cause:** Using wildcard `Access-Control-Allow-Origin: *` with credentials
**Solution:** Use explicit origins list (already fixed) ✅

### Issue: Cookie works in dev, not in production
**Cause:** Missing `secure=True` or HTTPS not enabled
**Solution:** Enable HTTPS and verify `secure=True` in production

---

## Security Notes

**✅ What's Now Protected:**
- Token NOT exposed in DOM (cannot be stolen via XSS)
- Token NOT sent in JavaScript context
- Automatic CSRF protection (SameSite=lax)
- Automatic expiration (browser handles it)

**🔒 Still Required:**
- HTTPS in production (for Secure flag)
- CSP headers to prevent XSS
- Regular security audits

---

## Rollback Plan (If Needed)

To revert to Bearer token method:

1. Update login endpoint to NOT set cookie:
   ```python
   # Comment out: response.set_cookie(...)
   ```

2. Update useAuthFetch to use localStorage:
   ```typescript
   const token = localStorage.getItem('token');
   // Use Bearer token...
   ```

3. Restore localStorage calls in components

**Recommendation:** Don't rollback - HttpOnly cookies are more secure.

---

## Timeline

- **Phase 1 (COMPLETE)** ✅
  - Backend: HttpOnly cookie support
  - Backend: Logout endpoint
  - Backend: Cookie + header auth support

- **Phase 2 (IN PROGRESS)** 🟡
  - Frontend: Update login form
  - Frontend: Update useAuthFetch hook  
  - Frontend: Remove localStorage

- **Phase 3 (PENDING)** 🔲
  - Test all components
  - Update documentation
  - Deploy to production

---

## References

- [MDN: HttpOnly Cookies](https://developer.mozilla.org/en-US/docs/Web/HTTP/Cookies#restrict_access_to_cookies)
- [OWASP: Session Management](https://owasp.org/www-community/attacks/csrf)
- [FastAPI: CORS](https://fastapi.tiangolo.com/tutorial/cors/)

---

**Last Updated:** February 27, 2026
