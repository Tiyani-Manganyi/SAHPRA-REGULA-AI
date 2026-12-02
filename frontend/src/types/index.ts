export interface DocumentItem { id:string; fileName:string; sourceKey:string; contentType:string; chunkCount:number; status:string; createdAtUtc:string; }
export interface ChatSource { fileName:string; sourceKey:string; pageOrSection:string; score:number; }
export interface ChatResponse { answer:string; sources:ChatSource[]; confidence?:string; }
export interface R2Object { key:string; size:number; lastModified:string|null; eTag:string|null; }
export interface FindingItem { findingRef:string; fileName:string; section:string; title:string; substance:string; status:string; priority:string; summary:string; }
