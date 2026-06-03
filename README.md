# Oraculo Numerico

Proyecto educativo en Python con dos partes:

- una maquina numerica de 5 estados que traduce digitos a palabras
- un verificador gramatical que valida frases de 5 palabras

La estructura completa de la frase es:

`articulo + sujeto + verbo + complemento + modificador`

## Estructura del proyecto

```text
.
|-- gui.py
|-- main.py
|-- oraculo_numerico.py
|-- word_grammar.py
|-- lexicons
|   |-- articulos.txt
|   |-- sujetos.txt
|   |-- verbos.txt
|   |-- complementos.txt
|   |-- modificadores.txt
|   `-- reglas_semanticas.txt
`-- tests
    `-- test_oraculo_numerico.py
```

## Maquina numerica

La maquina recorre 5 estados de proceso y luego termina en `qA`.

| Estado | Lee | Escribe |
|---|---|---|
| `q0` | `0-2` | articulo |
| `q1` | `3-6` | sujeto |
| `q2` | `0-5` | verbo |
| `q3` | `0-5` | complemento |
| `q4` | `6-9` | modificador |
| `qA` | fin | aceptacion |

Eso significa que una secuencia numerica valida siempre tiene 5 digitos.

Ejemplo de entrada valida:

```text
14459
```

## Grafo

El proyecto ya incluye el grafo de la maquina:

- en la GUI se dibuja visualmente y se anima paso a paso
- en consola se puede imprimir como resumen y como DOT

Comando:

```powershell
python main.py --grafo
```

Salida esperada:

- resumen de los 5 estados
- tabla de transiciones
- bloque DOT para pegar en Graphviz

## Vocabulario

No hay datos quemados en el codigo. Todo sale de los TXT dentro de `lexicons`.

Archivos obligatorios:

- `lexicons/articulos.txt`
- `lexicons/sujetos.txt`
- `lexicons/verbos.txt`
- `lexicons/complementos.txt`
- `lexicons/modificadores.txt`

Archivo opcional:

- `lexicons/reglas_semanticas.txt`

Reglas minimas para la maquina numerica:

- articulos: minimo 3
- sujetos: minimo 4
- verbos: minimo 6
- complementos: minimo 6
- modificadores: minimo 4

La vista `Vocabulario activo` en la GUI muestra solo las palabras que realmente usa la maquina en sus 5 estados.

## Verificador gramatical

El modo por palabras valida una frase de 5 palabras.

Orden esperado:

```text
articulo + sujeto + verbo + complemento + modificador
```

Valida:

- cantidad exacta de 5 palabras
- categoria correcta de cada palabra
- concordancia entre articulo y sujeto
- coherencia del complemento con el verbo
- que el complemento no sea igual al sujeto

Modos:

- `organizar`: clasifica y reordena
- `estricto`: exige el orden exacto

Ejemplos:

```powershell
python main.py --texto "juan el duerme pescado silencioso"
python main.py --texto "EL GATO COME PESCADO RAPIDO"
python main.py --texto "LOS JUAN COME PESCADO DEBIL"
python main.py --texto "EL GATO COME POEMA RAPIDO"
```

Interpretacion:

- `juan el duerme pescado silencioso` puede pasar en `organizar`
- `EL GATO COME PESCADO RAPIDO` debe pasar
- `LOS JUAN COME PESCADO DEBIL` debe fallar por concordancia
- `EL GATO COME POEMA RAPIDO` debe fallar si esa relacion esta bloqueada en `reglas_semanticas.txt`

## Formato de reglas semanticas

Archivo: `lexicons/reglas_semanticas.txt`

Formato:

```text
verbo:complemento
come:poema
corre:cuento
```

Cada linea define una combinacion incoherente que debe rechazarse.

## Interfaz grafica

Comando principal:

```powershell
python main.py --gui
```

Tambien puedes abrir la GUI con datos precargados:

```powershell
python main.py --gui 14459
python main.py --gui --texto "EL GATO COME PESCADO RAPIDO"
```

La GUI incluye:

- evaluacion numerica
- traza de ejecucion
- grafo animado de los 5 estados
- controles `Reproducir`, `Paso`, `Reiniciar` y `Copiar DOT`
- verificador gramatical
- boton para copiar el DOT del grafo
- boton para recargar los TXT

La interfaz ahora separa:

- una pestaña para la maquina numerica
- una pestaña para el verificador gramatical

Eso evita que todo quede aplastado en una sola pantalla. Dentro de la pestaña numerica el layout cambia entre dos columnas y una columna segun el ancho disponible.

## Consola

Modo numerico:

```powershell
python main.py 14459
```

Modo gramatical:

```powershell
python main.py --texto "EL GATO COME PESCADO RAPIDO"
python main.py --texto "juan el duerme pescado silencioso" --modo-palabras organizar
python main.py --texto "juan el duerme pescado silencioso" --modo-palabras estricto
```

Mostrar el grafo y luego seguir con una evaluacion:

```powershell
python main.py --grafo 14459
python main.py --grafo --texto "EL GATO COME PESCADO RAPIDO"
```

## Pruebas

Ejecutar pruebas:

```powershell
python -m unittest
```

## Comando final recomendado

Para usar todo bien desde la carpeta del proyecto:

```powershell
python main.py --gui
```

## Notas tecnicas

- la maquina numerica y el verificador gramatical son modulos separados
- el grafo refleja exactamente las transiciones reales de `oraculo_numerico.py`
- si un TXT obligatorio queda vacio, la maquina o el verificador lo reportan
- el modo numerico traduce por estado; la validacion gramatical fina ocurre en `word_grammar.py`
