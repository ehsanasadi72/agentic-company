const managedFileTypes = {
  txt: 'text/plain', md: 'text/markdown', csv: 'text/csv',
  html: 'text/html', htm: 'text/html', pdf: 'application/pdf',
} as const;

const imageFileTypes = {png:'image/png', jpg:'image/jpeg', jpeg:'image/jpeg', webp:'image/webp'} as const;
export type AttachmentMedia = (typeof managedFileTypes)[keyof typeof managedFileTypes]
  | (typeof imageFileTypes)[keyof typeof imageFileTypes];

const imageExtensions = {'image/png':'png', 'image/jpeg':'jpg', 'image/webp':'webp'} as const;

export function managedArtifactMedia(filename: string) {
  const dot = filename.lastIndexOf('.');
  if (dot <= 0) return null;
  const extension = filename.slice(dot + 1).toLowerCase();
  return Object.prototype.hasOwnProperty.call(managedFileTypes, extension)
    ? managedFileTypes[extension as keyof typeof managedFileTypes] : null;
}

export function conversationAttachment(file: File): {file:File; mediaType:AttachmentMedia} | null {
  const textType = managedArtifactMedia(file.name);
  if (textType) return {file, mediaType:textType};
  const extension = file.name.match(/\.([^.]+)$/)?.[1].toLowerCase() ?? '';
  if (Object.prototype.hasOwnProperty.call(imageFileTypes, extension))
    return {file, mediaType:imageFileTypes[extension as keyof typeof imageFileTypes]};
  if (!file.name.includes('.') && Object.prototype.hasOwnProperty.call(imageExtensions, file.type)) {
    const mediaType = file.type as keyof typeof imageExtensions;
    return {file:new File([file], `clipboard-image.${imageExtensions[mediaType]}`, {type:mediaType}), mediaType};
  }
  return null;
}
