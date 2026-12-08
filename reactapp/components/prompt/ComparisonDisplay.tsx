import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { ImageDistante, VideoDistante } from '@/components/format/MediaDistant';
import CodeBlock from '@/components/prompt/CodeBlock';
import { BotAvatar } from '@/components/user/bot-avatar';
import { UserAvatar } from '@/components/user/user-avatar';

interface ComparisonResponse {
  model_id: string;
  generated_response: string;
}

export interface ComparisonEntry {
  id?: string; // Identifiant de la comparaison en base, pour pouvoir la supprimer
  userPrompt: string;
  responses: ComparisonResponse[];
}

interface ComparisonDisplayProps {
  entry: ComparisonEntry;
  onSupprimer?: (id: string) => void;
}

const ComparisonDisplay: React.FC<ComparisonDisplayProps> = ({ entry, onSupprimer }) => {
  const { id, userPrompt, responses } = entry;
  const afficherContenu = (content: string) => {
    // Vérifie s'il s'agit d'une URL (image ou vidéo)
    if (typeof content === 'string' && content.startsWith('http') && (content.includes('edenai') || content.includes('storage'))) {
      return (
        <div className="rounded-lg overflow-hidden border bg-white p-2">
          {content.endsWith('.mp4') ? (
            <VideoDistante src={content} controls className="w-full max-h-[400px] rounded-lg" />
          ) : (
            <ImageDistante src={content} alt="Génération IA" className="w-full h-auto rounded-lg shadow-sm" />
          )}
          <a href={content} target="_blank" rel="noreferrer" className="text-xs text-blue-500 mt-2 block hover:underline">
            Ouvrir le lien original
          </a>
        </div>
      );
    }

    // Sinon, affiche en markdown
    return (
      <ReactMarkdown
        components={{
          pre: ({ node, ...props }) => (
            <div className="overflow-auto w-full bg-gray-800 text-white rounded-lg">
              <pre {...props} />
            </div>
          ),
          code({ node, className, children, ...props }) {
            const match = /language-(\w+)/.exec(className || '');
            return match ? (
              <CodeBlock language={match[1]} value={String(children).replace(/\n$/, '')} />
            ) : (
              <code className={className} {...props}>
                {children}
              </code>
            );
          },
          table({ node, ...props }) {
            return (
              <div className="overflow-auto rounded-lg border">
                <table className="min-w-full dark:border dark:text-black">
                  {props.children}
                </table>
              </div>
            );
          },
          th({ node, ...props }) {
            return (
              <th className="py-2 px-4 border-b-2 border-gray-200 bg-gray-200 text-left text-sm font-semibold text-gray-600 uppercase tracking-wider">
                {props.children}
              </th>
            );
          },
          td({ node, ...props }) {
            return (
              <td className="py-2 px-4 border-b border-gray-200 bg-white text-black text-sm">
                {props.children}
              </td>
            );
          },
        }}
        className="leading-7 text-sm overflow-hidden"
        remarkPlugins={[remarkGfm]}
      >
        {content}
      </ReactMarkdown>
    );
  };

  return (
    <div className="w-full">
      {/* MESSAGE DE L'UTILISATEUR : PLEINE LARGEUR */}
      <div className="p-3 sm:p-10 w-full flex justify-end items-start gap-x-3 sm:gap-x-8 rounded-lg">
        <div className="flex flex-col items-end w-9/12">
          <div className="text-sm text-black bg-gray-300 dark:bg-gray-300 dark:border font-semibold p-4 rounded-lg w-full relative text-right">
            <p>{userPrompt}</p>
          </div>
          {id && onSupprimer ? (
            <button
              type="button"
              onClick={() => onSupprimer(id)}
              className="mt-2 text-xs text-red-600 hover:underline"
            >
              Supprimer
            </button>
          ) : null}
        </div>
        <UserAvatar />
      </div>

      {/* RÉPONSES CÔTE À CÔTE */}
      <div className="flex flex-col md:flex-row gap-4 p-3 sm:p-10">
        {responses.map((response, index) => (
          <div
            key={index}
            className="flex-1 flex gap-4 items-start border rounded-lg p-4 bg-white dark:bg-[#111827]"
          >
            <BotAvatar />
            <div className="flex-1 text-sm dark:bg-[#111827] dark:text-white bg-transparent text-black font-semibold rounded-lg relative">
              <div className="mb-3 text-xs font-bold text-gray-500 uppercase tracking-wider">
                {response.model_id}
              </div>
              {afficherContenu(response.generated_response)}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};

export default ComparisonDisplay;
