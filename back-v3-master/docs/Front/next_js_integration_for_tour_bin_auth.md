# راهنمای پیاده‌سازی احراز هویت TourBin در Next.js

این سند به صورت گام‌به‌گام نحوهٔ اتصال فرانت‌اند (Next.js) به API احراز هویت جنگوی TourBin را برای توسعه‌دهندگان فرانت توضیح می‌دهد. مثال‌ها عمدتاً به زبان JavaScript/TypeScript هستند و دو رویکرد برای ذخیرهٔ توکن‌ها آورده شده: **پیشنهادی (کوکی HttpOnly برای refresh)** و **روش جایگزین (access در حافظه + refresh در localStorage)**.

> پیش‌فرض‌ها:
> - آدرس بک‌اند در `process.env.NEXT_PUBLIC_BACKEND_URL` تعریف شده است (مثلاً `https://api.tourbin.ai`).
> - APIهای ذکرشده در داکیومنت شما موجود هستند (OTP endpoint، password login، token refresh، profile).

---

## فهرست سریع

1. تنظیمات محیطی
2. نمونهٔ API client (fetch + axios)
3. عملیات پایه: requestOtp و verifyOtp و passwordLogin
4. مدیریت توکن‌ها — دو رویکرد
5. Hook و Context برای احراز هویت (`AuthProvider`, `useAuth`)
6. wrapper برای درخواست‌های احراز شده (`authFetch` / axios interceptor)
7. پشتیبانی از SSR / SSG (getServerSideProps / app router)
8. صفحهٔ ورود (OTP) با flow کامل
9. نکات امنیتی و خطایابی

---

## 1. تنظیمات محیطی

در فایل `.env.local` (در ریشهٔ پروژه Next.js) متغیرهای زیر را اضافه کنید:

```env
NEXT_PUBLIC_BACKEND_URL=https://api.tourbin.ai
NEXT_PUBLIC_OTP_ENDPOINT=/api/users/auth/phone/
NEXT_PUBLIC_PASSWORD_LOGIN_ENDPOINT=/api/users/login/password/
NEXT_PUBLIC_REFRESH_ENDPOINT=/api/users/token/refresh/
NEXT_PUBLIC_PROFILE_ENDPOINT=/api/users/profile/
```

در کد از `process.env.NEXT_PUBLIC_BACKEND_URL` و مسیرها برای ساخت URL کامل استفاده کنید.

---

## 2. نمونهٔ API client

دو نمونه می‌آوریم: `fetch` ساده و `axios` برای استفاده با interceptor.

### a) helper با fetch (ساده)

```ts
// lib/api.ts
const BACKEND = process.env.NEXT_PUBLIC_BACKEND_URL;

export async function apiFetch(path: string, options: RequestInit = {}) {
  const res = await fetch(`${BACKEND}${path}`, {
    credentials: 'include', // اگر می‌خواهید از کوکی‌ها استفاده کنید
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {})
    },
    ...options,
  });

  const text = await res.text();
  try {
    return { status: res.status, data: text ? JSON.parse(text) : null };
  } catch (e) {
    return { status: res.status, data: text };
  }
}
```

### b) axios client (پیشنهادی برای interceptor)

```ts
// lib/axiosClient.ts
import axios from 'axios';

const baseURL = process.env.NEXT_PUBLIC_BACKEND_URL;
export const axiosClient = axios.create({
  baseURL,
  withCredentials: true, // وقتی از کوکی httpOnly استفاده می‌کنید
  headers: {
    'Content-Type': 'application/json',
  }
});
```

---

## 3. عملیات پایه (OTP / Verify / Password Login / Refresh)

### Request OTP

```ts
// services/auth.ts
import { apiFetch } from '../lib/api';

export async function requestOtp(phone_number: string) {
  return apiFetch(process.env.NEXT_PUBLIC_OTP_ENDPOINT || '/api/users/auth/phone/', {
    method: 'POST',
    body: JSON.stringify({ phone_number })
  });
}
```

### Verify OTP

```ts
export async function verifyOtp(phone_number: string, otp: string) {
  return apiFetch(process.env.NEXT_PUBLIC_OTP_ENDPOINT || '/api/users/auth/phone/', {
    method: 'POST',
    body: JSON.stringify({ phone_number, otp })
  });
}
```

> نکته: اگر بک‌اند قرار است Refresh token را به شکل HttpOnly cookie ارسال کند، `verifyOtp` باید آن را روی Set-Cookie دریافت کند (و `credentials: 'include'` فعال باشد). در صورت عدم پشتیبانی بک‌اند، پاسخ شامل `access` و `refresh` خواهد بود و باید آن‌ها را از سمت کلاینت ذخیره کرد.

### Password Login

```ts
export async function passwordLogin(loginId: string, password: string) {
  return apiFetch(process.env.NEXT_PUBLIC_PASSWORD_LOGIN_ENDPOINT || '/api/users/login/password/', {
    method: 'POST',
    body: JSON.stringify({ login_id: loginId, password })
  });
}
```

### Refresh Token

```ts
export async function refreshAccess(refreshToken?: string) {
  // اگر از کوکی HttpOnly استفاده می‌کنید، نیازی به ارسال refreshToken در body نیست
  return apiFetch(process.env.NEXT_PUBLIC_REFRESH_ENDPOINT || '/api/users/token/refresh/', {
    method: 'POST',
    body: JSON.stringify({ refresh: refreshToken })
  });
}
```

---

## 4. مدیریت توکن‌ها — دو رویکرد

### الف) **پیشنهادی — کوکی HttpOnly برای refresh (امن‌تر)**

**ایده:** بک‌اند هنگام verify/ login، `refresh` token را به‌صورت `Set-Cookie: refresh=...; HttpOnly; Secure; SameSite=Strict` ارسال کند. در این حالت کلاینت نمی‌تواند refresh را بخواند، اما مرورگر آن را با درخواست‌های به دامنهٔ بک‌اند ارسال می‌کند (`credentials: 'include'`). `access` را می‌توان در حافظهٔ اپلیکیشن (React state / context) نگه داشت تا در برابر XSS ایمن‌تر باشد.

**مزایا:** XSS خطر سرقت refresh را ندارد، نیازی به ذخیرهٔ refresh در localStorage نیست.

**معایب:** نیاز به پیکربندی بک‌اند برای ارسال cookie و منطق رفرش روی endpoint که cookie را قبول کند.


### ب) **جایگزین — access در حافظه + refresh در secure storage (localStorage)**

**ایده:** اگر بک‌اند کوکی HttpOnly نداشت، باید هر دو توکن را در جواب ذخیره کنیم: `access` در حافظه و `refresh` در `localStorage`. این روش ساده‌تر پیاده‌سازی است ولی در برابر XSS آسیب‌پذیرتر است.

**توصیه:** اگر سرور شما امکان ارسال HttpOnly cookie را دارد، حتماً از آن استفاده کنید.

---

## 5. AuthProvider و useAuth Hook (مثال کامل)

### ساختار فایل‌ها

```
/contexts/AuthContext.tsx
/services/auth.ts  // قبلاً ساختیم
/lib/api.ts
/pages/_app.tsx
```

### AuthContext (TypeScript)

```tsx
// contexts/AuthContext.tsx
import React, { createContext, useContext, useEffect, useState } from 'react';
import { verifyOtp as verifyOtpApi, passwordLogin as passwordLoginApi, refreshAccess as refreshApi } from '../services/auth';

type User = any; // می‌توانید این را دقیق‌تر تایپ کنید

type AuthContextType = {
  user: User | null;
  accessToken: string | null;
  loginWithOtp: (phone: string, otp?: string) => Promise<any>;
  requestOtp: (phone: string) => Promise<any>;
  loginWithPassword: (loginId: string, password: string) => Promise<any>;
  logout: () => void;
  refresh: () => Promise<string | null>;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);

  // requestOtp wrapper
  const requestOtp = (phone: string) => verifyOtpApi(phone); // در بک‌اند مرحله اول هم همین endpoint رو استفاده کردیم

  const loginWithOtp = async (phone: string, otp?: string) => {
    const res = await verifyOtpApi(phone, otp || '');
    if (res.status >= 200 && res.status < 300) {
      // اگر سرور access/refresh ارسال کرد
      if (res.data.access) setAccessToken(res.data.access);
      if (res.data.user) setUser(res.data.user);
      // اگر بک‌اند Set-Cookie برای refresh فرستاد، نیازی به ذخیره‌سازی دستی نیست
    }
    return res;
  };

  const loginWithPassword = async (loginId: string, password: string) => {
    const res = await passwordLoginApi(loginId, password);
    if (res.status >= 200 && res.status < 300) {
      if (res.data.access) setAccessToken(res.data.access);
      if (res.data.user) setUser(res.data.user);
      if (res.data.refresh) {
        try { localStorage.setItem('refresh', res.data.refresh); } catch {};
      }
    }
    return res;
  };

  const refresh = async () => {
    const storedRefresh = typeof window !== 'undefined' ? localStorage.getItem('refresh') : null;
    const res = await refreshApi(storedRefresh || undefined);
    if (res.status >= 200 && res.status < 300 && res.data.access) {
      setAccessToken(res.data.access);
      return res.data.access;
    }
    // failed refresh
    setAccessToken(null);
    setUser(null);
    try { localStorage.removeItem('refresh'); } catch {}
    return null;
  };

  const logout = () => {
    setAccessToken(null);
    setUser(null);
    try { localStorage.removeItem('refresh'); } catch {}
    // در صورت نیاز، می‌توانید به یک endpoint خروج از سیستم بک‌اند نیز فراخوانی بزنید
  };

  // شما می‌توانید اینجا پروفایل را با accessToken فراخوانی کنید

  return (
    <AuthContext.Provider value={{ user, accessToken, loginWithOtp, requestOtp, loginWithPassword, logout, refresh }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used within AuthProvider');
  return ctx;
}
```

---

## 6. Request wrapper با auto-refresh

### الف) با `fetch`

```ts
// lib/authFetch.ts
import { apiFetch } from './api';
import { decodeJwt } from './jwt'; // می‌توانید کتابخانهٔ jwt-decode استفاده کنید

let inFlightRefresh: Promise<string | null> | null = null;

export async function authFetch(url: string, options: RequestInit = {}, getAccess: () => string | null, doRefresh: () => Promise<string | null>) {
  const token = getAccess();
  const headers = {
    ...(options.headers || {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {})
  };

  let res = await apiFetch(url, { ...options, headers });

  if (res.status === 401) {
    // try refresh once
    if (!inFlightRefresh) inFlightRefresh = doRefresh();
    const newAccess = await inFlightRefresh;
    inFlightRefresh = null;

    if (newAccess) {
      const retry = await apiFetch(url, { ...options, headers: { ...(options.headers || {}), Authorization: `Bearer ${newAccess}` } });
      return retry;
    }
  }

  return res;
}
```

### ب) با axios interceptor (مختصر)

```ts
// lib/axiosAuth.ts
import { axiosClient } from './axiosClient';

let isRefreshing = false;
let failedQueue: any[] = [];

const processQueue = (error: any, token: string | null = null) => {
  failedQueue.forEach(prom => prom[ error ? 'reject' : 'resolve' ](token));
  failedQueue = [];
};

export function setupAxiosInterceptors(getAccess: () => string | null, doRefresh: () => Promise<string | null>) {
  axiosClient.interceptors.request.use((config) => {
    const token = getAccess();
    if (token) config.headers!['Authorization'] = `Bearer ${token}`;
    return config;
  });

  axiosClient.interceptors.response.use(
    r => r,
    async (error) => {
      const originalRequest = error.config;
      if (error.response?.status === 401 && !originalRequest._retry) {
        if (isRefreshing) {
          return new Promise((resolve, reject) => {
            failedQueue.push({ resolve, reject });
          }).then(token => {
            originalRequest.headers['Authorization'] = 'Bearer ' + token;
            return axiosClient(originalRequest);
          });
        }

        originalRequest._retry = true;
        isRefreshing = true;

        const newToken = await doRefresh();
        isRefreshing = false;
        processQueue(null, newToken);

        if (newToken) {
          originalRequest.headers['Authorization'] = 'Bearer ' + newToken;
          return axiosClient(originalRequest);
        }
      }
      return Promise.reject(error);
    }
  );
}
```

---

## 7. پشتیبانی از SSR / SSG

### getServerSideProps (pages directory)

اگر از app router استفاده نمی‌کنید و نیاز دارید در سرور پروفایل را بخوانید:

```ts
export const getServerSideProps = async (ctx) => {
  const cookie = ctx.req.headers.cookie || '';
  // اگر refresh در cookie ذخیره شده، می‌توانید روی سرور به /token/refresh/ درخواست بزنید
  // یا اگر access هم در cookie است، مستقیم /profile/ را بخوانید

  const res = await fetch(`${process.env.NEXT_PUBLIC_BACKEND_URL}/api/users/profile/`, {
    headers: {
      cookie,
      'Content-Type': 'application/json'
    }
  });

  if (res.ok) {
    const user = await res.json();
    return { props: { user } };
  }

  return { props: {} };
};
```

### app router + server components

در صورت استفاده از `app` router، می‌توانید در سرور کامپوننت یا layout پروفایل را با ارسال کوکی‌ها به بک‌اند بارگذاری کنید.

---

## 8. نمونه صفحهٔ OTP (Flow)

این یک flow سادهٔ OTP است:

1. کاربر شماره را وارد می‌کند -> `requestOtp(phone)`
2. UI نمایش می‌دهد "کد ارسال شد" و فرم وارد کردن OTP را نشان می‌دهد
3. کاربر کد را وارد می‌کند -> `loginWithOtp(phone, otp)`
4. در صورت موفقیت به صفحهٔ اصلی هدایت می‌شود

```tsx
// pages/auth/otp.tsx
import React, { useState } from 'react';
import { useAuth } from '../../contexts/AuthContext';

export default function OtpPage(){
  const { requestOtp, loginWithOtp } = useAuth();
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');
  const [step, setStep] = useState<"enter"|"verify">('enter');

  async function onRequest(){
    const r = await requestOtp(phone);
    if (r.status >= 200 && r.status < 300) setStep('verify');
  }

  async function onVerify(){
    const r = await loginWithOtp(phone, otp);
    if (r.status >= 200 && r.status < 300) {
      // redirect to dashboard
      window.location.href = '/';
    }
  }

  return (
    <div>
      {step === 'enter' ? (
        <>
          <input value={phone} onChange={e => setPhone(e.target.value)} placeholder='+989...' />
          <button onClick={onRequest}>دریافت کد</button>
        </>
      ) : (
        <>
          <input value={otp} onChange={e => setOtp(e.target.value)} placeholder='کد 6 رقمی' />
          <button onClick={onVerify}>تایید و ورود</button>
        </>
      )}
    </div>
  );
}
```

---

## 9. نکات امنیتی و عیب‌یابی

- **کوکی HttpOnly** را اگر ممکن است فعال کنید: `Set-Cookie: refresh=...; HttpOnly; Secure; SameSite=Strict; Path=/api/users/`.
- همیشه از HTTPS در production استفاده کنید.
- **Access** را در حافظه نگه دارید (React state / context). این باعث کاهش حملهٔ XSS می‌شود.
- روی 401‌ها ابتدا تلاش کنید refresh کنید، سپس user را از سیستم خارج کنید.
- هنگام توسعه از حالت DEBUG که OTP در پاسخ می‌آید استفاده کنید، اما در production حتماً آن را غیر فعال کنید.
- برای اشکال‌زدایی JWT، می‌توانید `jwt.io` یا `jwt-decode` برای بررسی claimها استفاده کنید.

---

## جمع‌بندی و پیشنهادات عملی

- اگر می‌توانید، backend را طوری تنظیم کنید که `refresh token` را در **کوکی HttpOnly** قرار دهد و frontend فقط `access` را در حافظه نگهدارد. این امن‌ترین گزینه است.
- از `axios` با interceptor برای اتو-رفرش آسان استفاده کنید (مثال بالا).
- برای SSR، از cookieها استفاده کنید تا session در سرور هم قابل بررسی باشد.

---

اگر خواستی من می‌توانم:
- همین مثال‌ها را به TypeScript کامل تبدیل کنم، یا
- یک بستهٔ آماده (`hooks` + `axios` + صفحات نمونه) ساخته و به صورت فایل ZIP برای دانلود آماده کنم، یا
- کدهای مربوط به راه‌اندازی backend برای ارسال HttpOnly cookie را بنویسم تا هماهنگ شوید.

بگو کدام را می‌خواهی تا من ادامه بدم.

