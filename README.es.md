# HyperOS 4 para el Redmi 14C 4G (`lake`)

[English](README.md) · **Español**

Port no oficial de **HyperOS 4 (Android 17)** para el Redmi 14C 4G, que Xiaomi dejó fuera de su calendario global de HyperOS 4.

Usa el sistema del Redmi 15C 4G (`dew`, de la misma familia Helio G81) y conserva el núcleo y los controladores del 14C.

> [!IMPORTANT]
> **Aquí no hay una ROM lista para descargar.** Este repositorio solo tiene scripts e instrucciones. Tú descargas dos ROM oficiales de los servidores de Xiaomi y tu PC construye la imagen. No se redistribuye ningún archivo de Xiaomi.

> [!WARNING]
> - **Instalarlo borra todo lo que haya en el móvil.**
> - Está probado en **un solo móvil**: Redmi 14C 4G, modelo **2409BRN2CY**, versión europea, con 8 GB de RAM. En otros `lake`, como el POCO C75, no está probado.
> - Un error al flashear puede dejar un móvil inservible, y no se conoce forma de rescatar este modelo en casa si se daña su preloader. Lo haces bajo tu responsabilidad.
> - No está afiliado a Xiaomi ni cuenta con su respaldo.

## Qué funciona

| Función | Estado |
|---|---|
| Táctil, giro de pantalla y animaciones | ✅ Funciona |
| Wifi, Bluetooth y ubicación | ✅ Funciona |
| SIM y datos móviles (LTE) | ✅ Funciona |
| Altavoz y micrófono | ✅ Funciona |
| Huella | ✅ Funciona |
| Cámara | ✅ Funciona, con la app de cámara del 14C |
| SELinux en modo estricto y cifrado | ✅ Activos |
| 60 / 90 Hz | ✅ En uso. Aparecen 120 Hz, sin probar |
| Llamadas | ❓ Sin confirmar |
| Pagos por NFC, pagos tipo Alipay/WeChat y FIDO | ❓ Sin probar; puede que algunos no vayan |
| Brillo automático | ❓ Sin confirmar; usa la curva del 15C |
| Actualizaciones del sistema (OTA) | ❌ Quitadas a propósito: son de otro móvil |

**Qué se ha probado exactamente:** el port se usa a diario en ese móvil. Esa instalación llevaba los mismos cambios, más la clave USB opcional y un ajuste extra que no sirvió de nada, y se actualizó sobre una versión anterior. La imagen que generan por defecto estos scripts está verificada en el PC, pero aún no se ha instalado desde cero.

**Fallo conocido:** si interrumpes la animación de apertura de una app y la vuelves a cerrar, el launcher puede dar un tirón.

## Qué necesitas

- Un **Redmi 14C 4G** que se identifique como `lake`, con el bootloader **desbloqueado**.
- Un PC con **Linux**, unos **60 GB** libres y un buen cable USB. Lo construí en un Linux basado en Arch; no está probado en otras distribuciones ni en Windows.
- Batería al **60 % o más**.
- Una **copia completa** de tus fotos, chats y archivos, guardada **fuera** del móvil.
- Las contraseñas de tus cuentas de Google y Xiaomi. El móvil puede pedirlas después del borrado.

## Paso a paso

### 1. Comprueba tu móvil

En **Ajustes → Sobre el teléfono**, mira el modelo. Después activa la depuración USB: pulsa 7 veces sobre la versión del sistema y entra en **Ajustes → Ajustes adicionales → Opciones de desarrollador → Depuración USB**. Conecta el móvil y acepta el aviso de su pantalla.

```bash
adb shell getprop ro.product.device
```

Tiene que responder `lake`. Si dice otra cosa, no sigas.

### 2. Desbloquea el bootloader

Si ya lo tienes desbloqueado, pasa al paso 3.

Se hace con el proceso oficial de Xiaomi: pide permiso en la app **Xiaomi Community** y usa después su herramienta **Mi Unlock**. Los requisitos y la espera los decide Xiaomi. **Desbloquear también borra el móvil.**

> [!CAUTION]
> No vuelvas a bloquear el bootloader con el port instalado. El móvil podría dejar de arrancar.

### 3. Instala las herramientas en el PC

En Arch, CachyOS, Manjaro o similares:

```bash
sudo pacman -S --needed android-tools erofs-utils python git
```

En otras distribuciones necesitas `adb`, `fastboot`, `lpmake`, `lpunpack`, `simg2img`, `mkfs.erofs` / `fsck.erofs` (usé erofs-utils 1.9.4) y Python 3.11 o posterior.

### 4. Descarga este proyecto y las dos ROM

```bash
git clone https://github.com/olilio3/hyperos4-redmi14c-lake.git
```

```bash
cd hyperos4-redmi14c-lake && mkdir -p roms
```

Redmi 15C, HyperOS 4 (5,5 GB):

```bash
curl -fL -C - --output-dir roms -O https://cdnorg.d.miui.com/OS4.0.3.0.XBNEUXM/dew_eea_global-ota_full-OS4.0.3.0.XBNEUXM-user-17.0-421e79828d.zip
```

Redmi 14C, HyperOS 3 (6,9 GB). También sirve para volver atrás:

```bash
curl -fL -C - --output-dir roms -O https://cdnorg.d.miui.com/OS3.0.305.0.WGTEUXM/lake_eea_global_images_OS3.0.305.0.WGTEUXM_20261125.0000.00_16.0_eea_1972e7bc14.tgz
```

No les cambies el nombre ni las descomprimas. Si se corta una descarga, repite la misma orden y continuará. Usa exactamente estas versiones: con otras, la construcción se detiene.

> [!CAUTION]
> No ejecutes nunca los scripts `flash_all` que vienen dentro de las ROM de Xiaomi. También escriben el bootloader, y `flash_all_lock` lo vuelve a bloquear. **No flashees nunca la ROM del 15C en un 14C.**

### 5. Construye la imagen

Este paso no toca el móvil.

```bash
bash scripts/build.sh
```

Comprueba las descargas, construye la imagen, desempaqueta el resultado y confirma que solo han cambiado los archivos previstos. Tiene que terminar con `Everything matches` y `Done`.

<details>
<summary>Opcional: acceso por USB desde el primer arranque</summary>

Si quieres poder leer los registros cuando algo falle, constrúyela con la clave pública de tu PC:

```bash
bash scripts/build.sh --adb-key ~/.android/adbkey.pub
```

Esa imagen da a tu PC acceso de depuración USB sin preguntar. **No la compartas.**
</details>

### 6. Pon el móvil en modo fastboot

Apágalo. Mantén pulsados **bajar volumen + encendido** hasta ver FASTBOOT y conéctalo al PC. Después:

```bash
bash scripts/flash.sh check
```

Solo lee. Tiene que decir `All correct`. Si dice `STOP`, no lo fuerces: el mensaje indica el motivo.

> Si `fastboot` no ve el móvil, prueba otro cable u otro puerto. En algunas distribuciones también hacen falta las reglas udev de Android.

### 7. Instala

> [!CAUTION]
> **Esto borra todo lo que haya en el móvil.** Comprueba antes tu copia. No desconectes el cable hasta que termine.

```bash
bash scripts/flash.sh port ERASE-MY-DATA
```

Tarda unos 5 minutos. El móvil se reinicia solo y **el primer arranque puede durar hasta 15 minutos**. Es normal que parezca parado en el logo.

### 8. Después del primer arranque

Configura el móvil y prueba llamadas, cámara, huella y sonido antes de recuperar tus cosas.

**Si no ves animaciones**, puede que el móvil esté clasificado como de gama baja. Activa la depuración USB y también **Depuración USB (ajustes de seguridad)**, y ejecuta:

```bash
adb shell settings put system deviceLevelList v:1,c:3,g:3
```

```bash
adb reboot
```

## Volver al sistema oficial

Esto instala el HyperOS 3 oficial y **lo borra todo**. Con el móvil en modo fastboot:

```bash
bash scripts/flash.sh stock ERASE-MY-DATA
```

Lo probé antes de instalar el port. Conserva la carpeta `work`: hace falta para volver atrás.

## Si algo va mal

| Qué pasa | Qué hacer |
|---|---|
| La construcción se detiene al comprobar las descargas | Borra ese archivo y descárgalo otra vez |
| `STOP: … anti-rollback level` | Tu móvil tiene un firmware más nuevo de lo que admiten estas ROM. No sigas |
| `STOP: the active slot is not a` | No cambies la ranura a mano. La otra puede tener un firmware antiguo |
| Falla una escritura a medias | Deja el móvil en fastboot y enchufado, cambia de cable o puerto y repite la misma orden |
| Más de 15 minutos en el logo | Mantén pulsados **bajar volumen + encendido** para volver a fastboot y vuelve al sistema oficial |

Si abres una [incidencia](../../issues), indica tu modelo exacto, el paso y el mensaje completo. **No subas nunca copias de `nvram`, `nvdata` o `persist`, ni capturas donde se vea tu IMEI.**

## Root (opcional)

El port funciona sin root. Si lo quieres, la [guía oficial de KernelSU](https://kernelsu.org/guide/installation.html) explica cómo parchear `init_boot`:

- El archivo que hay que parchear es `work/out/init_boot.img`.
- La versión del núcleo (KMI) es `android15-6.6`.
- Escríbelo solo en `init_boot_a`. Para quitar el root, vuelve a flashear el archivo original.

Las apps de bancos y pagos pueden dejar de funcionar.

## Cómo está hecho

| De dónde sale | Particiones |
|---|---|
| Redmi 15C, HyperOS 4 (`OS4.0.3.0.XBNEUXM`) | `system`, `system_ext`, `product`, `mi_ext` |
| Redmi 14C, HyperOS 3 (`OS3.0.305.0.WGTEUXM`) | `boot`, `init_boot`, `vendor_boot`, `dtbo`, `vendor`, `vendor_dlkm`, `odm_dlkm`, `system_dlkm` |

`system` y `system_ext` quedan intactas. Los cambios son pocos:

- **`vendor`**: el nivel VINTF pasa de 6 a 7, porque Android 17 ya no incluye el 6.
- **`product`**: declara los servicios de hardware propios del 14C; usa su configuración de pantalla, sus ajustes de dispositivo y su app de cámara; sube la clase de rendimiento para que se vean las animaciones; quita el actualizador.
- **`mi_ext`**: el nombre del dispositivo.

Está todo en [`scripts/make_patches.py`](scripts/make_patches.py). `flash.sh` no escribe nunca el preloader, `lk`, el módem, `nvram`, `persist` ni la ranura B.

## Créditos y licencia

- Investigación que ayudó: [rianprei/poco-c75-lake-kernel](https://github.com/rianprei/poco-c75-lake-kernel), [Faaaliskas/android_device_xiaomi_lake-pond](https://github.com/Faaaliskas/android_device_xiaomi_lake-pond) y [TeamWin/android_device_xiaomi_lake](https://github.com/TeamWin/android_device_xiaomi_lake).
- Hecho con ayuda de IA (Claude) y probado en un móvil real.
- Los scripts tienen [licencia Apache 2.0](LICENSE). HyperOS y sus archivos pertenecen a Xiaomi y no se incluyen.
