import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import { onAuthStateChanged, signOut, type User } from 'firebase/auth';
import { auth } from '../firebase';
type AuthUser={id:string;email:string;fullName:string;emailVerified:boolean};
type AuthContextValue={user:AuthUser|null;token:string|null;firebaseUser:User|null;loading:boolean;logout:()=>Promise<void>;refresh:()=>Promise<void>};
const AuthContext=createContext<AuthContextValue|null>(null);
export function AuthProvider({children}:{children:ReactNode}){
 const [firebaseUser,setFirebaseUser]=useState<User|null>(null); const [loading,setLoading]=useState(true); const [token,setToken]=useState<string|null>(null);
 useEffect(()=>onAuthStateChanged(auth,async u=>{setFirebaseUser(u); if(u){try{setToken(await u.getIdToken())}catch{setToken(null)}}else setToken(null);setLoading(false)}),[]);
 const user=firebaseUser?{id:firebaseUser.uid,email:firebaseUser.email||'',fullName:firebaseUser.displayName||firebaseUser.email?.split('@')[0]||'User',emailVerified:firebaseUser.emailVerified}:null;
 const value=useMemo(()=>({user,token,firebaseUser,loading,logout:async()=>{await signOut(auth)},refresh:async()=>{await firebaseUser?.reload();setFirebaseUser(auth.currentUser);setToken(await auth.currentUser?.getIdToken(true)||null)}}),[user,token,firebaseUser,loading]);
 return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}
export function useAuth(){const value=useContext(AuthContext);if(!value)throw new Error('useAuth must be used inside AuthProvider');return value}
