import { useState } from "react";
import { useQueryClient } from "@tanstack/react-query";
import { PlugZap, ExternalLink } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Field } from "@/components/ui/field";
import { apiClient, configureApiClient } from "@/lib/api/client";
import { getApiBaseUrl } from "@/config/env";
export function Settings() {
  const [url, setUrl] = useState(getApiBaseUrl() ?? "");
  const [status, setStatus] = useState("");
  const [pending, setPending] = useState(false);
  const queryClient = useQueryClient();
  return (
    <div className="terminal-two-column">
      <section className="terminal-band">
        <div className="terminal-band-heading">Фінансовий сервіс</div>
        <form
          onSubmit={async (e) => {
            e.preventDefault();
            setStatus("");
            let parsed: URL;
            try {
              parsed = new URL(url);
              if (
                parsed.protocol !== "https:" &&
                !(
                  parsed.protocol === "http:" &&
                  ["localhost", "127.0.0.1"].includes(parsed.hostname)
                )
              )
                throw new Error();
              if (parsed.username || parsed.password || parsed.search || parsed.hash)
                throw new Error();
            } catch {
              setStatus(
                "Укажіть коректну HTTPS-адресу сервісу без паролів, параметрів або /api/v1.",
              );
              return;
            }
            setPending(true);
            configureApiClient(parsed.href.replace(/\/+$/, ""));
            try {
              await apiClient.getHealth();
              await queryClient.invalidateQueries({ queryKey: ["backend"] });
              setStatus("Фінансовий сервіс підключено для цієї сесії.");
            } catch {
              setStatus(
                "Сервіс недоступний. Перевірте адресу та дозволений доступ для цього сайту.",
              );
              await queryClient.invalidateQueries({ queryKey: ["backend"] });
            } finally {
              setPending(false);
            }
          }}
        >
          <Field
            label="Адреса Python фінансового сервісу"
            description="Підключення діє до оновлення сторінки. Постійна адреса задається під час розгортання."
          >
            <Input
              type="url"
              value={url}
              onChange={(e) => setUrl(e.target.value)}
              placeholder="https://"
            />
          </Field>
          <Button className="mt-4" loading={pending}>
            <PlugZap />
            Перевірити підключення
          </Button>
        </form>
        {status && (
          <p role="status" className="terminal-notice">
            {status}
          </p>
        )}
        <div className="terminal-section terminal-band">
          <div className="terminal-band-heading">Припущення моделі</div>
          <ul className="text-sm text-muted-foreground space-y-4 leading-relaxed">
            <li>
              Початковий капітал у гривні; конвертація за історичним курсом НБУ на дату старту.
            </li>
            <li>Дробові частки активів; ребалансування на закритті першої сесії NYSE місяця.</li>
            <li>Поточна ставка без ризику та мінімальна прийнятна дохідність — 0%.</li>
            <li>Комісії, спреди, внески, виплати та податки не враховані.</li>
            <li>
              Монте-Карло: сталі історичні середні та коваріація, нормальні логарифмічні дохідності.
              Екстремальні ризики можуть бути недооцінені.
            </li>
          </ul>
        </div>
      </section>
      <section className="terminal-band">
        <div className="terminal-band-heading">Перевірені джерела</div>
        {[
          ["Yahoo Finance", "Історичні ціни активів", "https://finance.yahoo.com/"],
          ["Національний банк України", "Офіційний курс USD / UAH", "https://bank.gov.ua/"],
          ["NYSE · XNYS", "Торгові сесії та свята", "https://www.nyse.com/markets/hours-calendars"],
        ].map(([name, description, href]) => (
          <div className="py-5 border-b border-border-subtle" key={name}>
            <a
              className="text-sm flex items-center justify-between"
              href={href}
              target="_blank"
              rel="noreferrer"
            >
              {name}
              <ExternalLink className="size-3 text-muted-foreground" />
            </a>
            <p className="text-xs text-muted-foreground mt-2">{description}</p>
          </div>
        ))}
      </section>
    </div>
  );
}
