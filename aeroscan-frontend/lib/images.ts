import { useEffect, useState } from "react";

export function imageError(file: Blob) {
  if (!["image/jpeg", "image/jpg", "image/png"].includes(file.type)) return "Choose a JPEG or PNG image.";
  if (!file.size) return "The image file is empty.";
  if (file.size > 10 * 1024 * 1024) return "Choose an image of 10 MiB or less.";
  return null;
}

export function useImageUrl(file?: Blob) {
  const [url, setUrl] = useState<string>();
  useEffect(() => {
    if (!file) { setUrl(undefined); return; }
    const next = URL.createObjectURL(file);
    setUrl(next);
    return () => URL.revokeObjectURL(next);
  }, [file]);
  return url;
}
