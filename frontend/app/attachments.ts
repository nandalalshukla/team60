const fileTypes = {
  pdf: "application/pdf",
  jpg: "image/jpeg",
  jpeg: "image/jpeg",
  png: "image/png",
  webp: "image/webp",
  txt: "text/plain",
  md: "text/plain",
  csv: "text/plain",
} as const;

export const attachmentAccept = Object.keys(fileTypes).map((extension) => `.${extension}`).join(",");
export const maxAttachmentCount = 3;
export const maxAttachmentBytes = 3 * 1024 * 1024;

export function attachmentType(file: File) {
  const extension = file.name.split(".").at(-1)?.toLowerCase() ?? "";
  return Object.hasOwn(fileTypes, extension) ? fileTypes[extension as keyof typeof fileTypes] : undefined;
}

export async function encodeAttachment(file: File) {
  const mime_type = attachmentType(file);
  if (!mime_type) throw new Error("Unsupported attachment type");

  const data = await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => {
      if (typeof reader.result !== "string") return reject(new Error("Could not read attachment"));
      resolve(reader.result.slice(reader.result.indexOf(",") + 1));
    };
    reader.onerror = () => reject(new Error("Could not read attachment"));
    reader.readAsDataURL(file);
  });
  return { mime_type, data };
}
